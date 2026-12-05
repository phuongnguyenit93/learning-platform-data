# HTTP 200, 201, 202, 204, and 410 Meanings by Endpoint

In the Open Service Broker API (OSB API), the HTTP status code is part of the contract between the platform and the service broker. The same code can carry different meanings depending on the endpoint and operation state. For example, `200 OK` can mean the catalog was returned, an update completed, or a DELETE removed a resource; `201 Created` is used when provision or bind creates a new resource; `202 Accepted` indicates the operation is being processed asynchronously; `410 Gone` is used in cases where the resource to be deleted no longer exists.

A common point of confusion is `204 No Content`. This code is valid in general HTTP when an operation succeeds and has no response body, but it is not a success code specified by OSB API v2.17 for the lifecycle endpoints covered here. An OSB platform may treat 2xx codes other than the specified ones as failures. Therefore, the broker must select status codes according to the specific endpoint and actual state, rather than relying solely on general HTTP meanings.

This lesson places `200`, `201`, `202`, `204`, and `410` in the context of each `SPRING_CLOUD_SERVICE_BROKER` endpoint, while explaining how to return responses, handle retries, poll, and avoid creating orphaned resources.

## 1. Why Understand Status Codes by Endpoint?

The platform is the client of the OSB API. It does not infer the broker's intent from log contents or internal state; it decides the next step based on the HTTP response and body according to the protocol contract.

For example:

- When `GET /v2/catalog` returns `200 OK`, the platform reads the list of services and plans.
- When `PUT /v2/service_instances/{instance_id}` returns `201 Created`, the platform understands a new instance has been created.
- When `PATCH /v2/service_instances/{instance_id}` returns `200 OK`, the platform understands the changes have been applied synchronously.
- When `PUT` to create a binding returns `202 Accepted`, the platform starts polling the binding's `last_operation` endpoint.
- When `DELETE` on a service instance returns `410 Gone`, the platform understands the instance no longer exists and can forget that resource.

If the broker returns a code that violates the contract, the platform may mark the operation as failed, retry, retain stale resource records, or trigger orphan mitigation. An operation that succeeded at the provider can still be treated as failed by the platform if the broker returns the wrong HTTP status.

## 2. Quick Reference Table of the Five Codes

| Code | Meaning in OSB API | Operational interpretation |
|---|---|---|
| `200 OK` | Request processed successfully for the endpoint; typically a synchronous operation or read result | The result is ready for the platform to use |
| `201 Created` | New provision or binding created successfully | A new resource has been created; the response may include metadata, dashboard URL, or credentials depending on the endpoint |
| `202 Accepted` | Operation accepted and running asynchronously | Not yet considered complete; the platform must poll `last_operation` |
| `204 No Content` | General HTTP: request succeeded with no body | Not a specified OSB success code for the endpoints in this lesson; do not use in place of `200` or `201` |
| `410 Gone` | The resource to delete no longer exists; or the polling result of an asynchronous delete has reached the state where the resource can be forgotten | The platform can remove the resource from its registry in the proper delete context |

These codes are not arbitrarily interchangeable. In particular, `202` does not mean the resource is ready; `201` is not a code for update; `410` is not a generic response for every missing GET; and `204` cannot replace an empty response body `{}` with status `200` when OSB requires it.

## 3. `200 OK`: Synchronous Success or Reading Data

`200 OK` is typically used when the broker finishes processing within the duration of the HTTP request or when the endpoint returns existing data. In the OSB API, the response body depends on the endpoint.

Typical cases:

- `GET /v2/catalog`: returns the catalog JSON.
- `GET /v2/service_instances/{instance_id}`: returns instance details if the catalog declares `instances_retrievable=true`.
- `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}`: returns the binding if the catalog declares `bindings_retrievable=true`.
- `GET .../last_operation`: returns operation state such as `in progress`, `succeeded`, or `failed`.
- `PATCH` update instance: returns `200` when changes have been applied or the request produces no changes.
- `DELETE` deprovision or unbind: returns `200` when the resource has been deleted synchronously.

For provision and bind, `200` has a narrower meaning: it can be used for a repeated request where the resource already exists, is complete, and has the exact same attributes/parameters as the current request. It does not replace `201 Created` when the broker has just created a new resource.

### Response Body of `200`

There is no rule that "every `200` must have JSON data" or "every `200` has an empty body." For example:

- Catalog and GET resource endpoints require a body containing data.
- Synchronous update and synchronous DELETE typically use an empty JSON object `{}` per the endpoint specification.
- `last_operation` requires a body containing `state`.
- An unchanged repeated provision may return the provision response model.
- A repeated bind with the same parameters returns the corresponding binding response, including credentials if the broker supports generating credentials.

Therefore, when implementing controllers or response adapters, check both the status and the endpoint's body schema.

## 4. `201 Created`: Provision or Bind Creates a New Resource

`201 Created` informs the platform that the broker created a new resource as a result of the current request. In OSB API v2.17, the two primary lifecycle flows using this code are provisioning a service instance and creating a service binding.

### Provisioning a Service Instance

Request:

```http
PUT /v2/service_instances/instance-42?service_id=postgres-service&plan_id=standard HTTP/1.1
X-Broker-API-Version: 2.17
Content-Type: application/json
```

```json
{
  "service_id": "postgres-service",
  "plan_id": "standard",
  "organization_guid": "org-7",
  "space_guid": "space-3",
  "parameters": {
    "storage_gb": 100
  }
}
```

If the database is created and the broker has confirmed the resource is ready synchronously, the response is:

```http
HTTP/1.1 201 Created
Content-Type: application/json
```

```json
{
  "dashboard_url": "https://console.example.net/databases/db-42"
}
```

`201` must reflect that the instance has been provisioned. If the provider has only accepted a job or the resource is still initializing, the broker must not pretend completion with `201`; it must use `202` if the request accepts async and the broker supports it.

### Creating a Service Binding

When the broker creates new credentials for a binding, the synchronous success response uses `201 Created`:

```http
HTTP/1.1 201 Created
Content-Type: application/json
```

```json
{
  "credentials": {
    "hostname": "postgres.internal.example",
    "port": 5432,
    "database": "orders",
    "username": "orders_app",
    "password": "<generated-secret>"
  }
}
```

The platform uses this information to supply the service binding to the consumer. The broker must protect credentials and return them only in the appropriate responses.

### When Not to Use `201`?

- Updating an instance does not create a new instance, so use `200` when synchronous or `202` when processing in the background.
- Deprovision and unbind are delete operations; use `200` when completed synchronously or `202` when deleting asynchronously.
- Repeated provision/bind requests with identical attributes where the resource already exists can use `200` under the specification's conditions, rather than creating it anew.

## 5. `202 Accepted`: Request Accepted, Operation Not Yet Complete

`202 Accepted` is the initial success response for an asynchronous operation. It means the broker has received and recorded the work, not that the resource is ready or credentials have been issued.

The OSB API requires the query parameter `accepts_incomplete=true` in the request before the broker can return an asynchronous response. If the broker can only process an operation asynchronously but the request does not accept async, the broker must return `422 Unprocessable Entity` with error code `AsyncRequired`.

Example request:

```http
PUT /v2/service_instances/instance-42?service_id=postgres-service&plan_id=production&accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.17
Content-Type: application/json
```

Response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "operation": "provision-op-42"
}
```

The platform uses the operation ID to call `last_operation`. The broker must durably persist the operation state before returning `202`, because the HTTP connection ends while the worker continues processing.

### Operations That Can Use `202`

In OSB API v2.17, provision, update, and deprovision support async mechanisms; binding and unbinding also support async mechanisms when the platform sends `accepts_incomplete=true` and the broker implements support for them. Therefore, do not assume binding or unbinding must always be synchronous.

| Endpoint | Async condition | Polling endpoint |
|---|---|---|
| `PUT /v2/service_instances/{id}` | `accepts_incomplete=true` | `/v2/service_instances/{id}/last_operation` |
| `PATCH /v2/service_instances/{id}` | `accepts_incomplete=true` | `/v2/service_instances/{id}/last_operation` |
| `DELETE /v2/service_instances/{id}` | `accepts_incomplete=true` | `/v2/service_instances/{id}/last_operation` |
| `PUT /v2/service_instances/{id}/service_bindings/{binding_id}` | `accepts_incomplete=true` | `.../service_bindings/{binding_id}/last_operation` |
| `DELETE /v2/service_instances/{id}/service_bindings/{binding_id}` | `accepts_incomplete=true` | `.../service_bindings/{binding_id}/last_operation` |

With a `202` response for bind, the broker does not return credentials in the initial response. The platform waits for the operation to succeed and then fetches the binding information via the fetch binding endpoint if supported, or via the mechanism used by the API version and platform.

## 6. `204 No Content`: Why Is It Not Used Instead of `200` in OSB?

In general HTTP semantics, `204 No Content` indicates that the request succeeded and there is no response body. That might seem suitable for certain DELETE or update operations that do not need to return data.

However, the OSB API specifies exact status codes for each endpoint. The platform response interpretation table clearly states the supported success codes: `200`, `201`, and `202` depending on the operation type. Other 2xx codes, including `204`, are treated as invalid/failed responses for provision, deprovision, binding, unbinding, and update.

Incorrect example:

```http
DELETE /v2/service_instances/instance-42?service_id=postgres-service&plan_id=standard HTTP/1.1
```

```http
HTTP/1.1 204 No Content
```

Even though the provider deleted the database, an OSB platform may treat the `204` response as a failure and continue keeping the service instance in its registry or execute orphan handling. The correct approach for synchronous deletion is:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{}
```

Do not choose `204` merely because the body is empty. Adhere to the status code and response body specified by the OSB endpoint.

## 7. `410 Gone`: Resource No Longer Exists During Delete Operations

`410 Gone` is used by the OSB API to indicate that the service instance or service binding to be deleted does not exist. This is distinct from a temporary provider failure or a malformed request.

### DELETE Service Binding

```http
DELETE /v2/service_instances/instance-42/service_bindings/binding-7?service_id=postgres-service&plan_id=standard HTTP/1.1
X-Broker-API-Version: 2.17
```

If the binding does not exist, the broker returns:

```http
HTTP/1.1 410 Gone
Content-Type: application/json
```

```json
{
  "description": "Service Binding does not exist."
}
```

### DELETE Service Instance

If the instance does not exist:

```http
HTTP/1.1 410 Gone
Content-Type: application/json
```

```json
{
  "description": "Service Instance does not exist."
}
```

In both cases, the platform can consider the deletion goal achieved and forget the resource. This is an important property that allows DELETE retries to finish safely when the resource was already deleted by a previous call or removed out-of-band.

### Do Not Use `410` Instead of `404` on All Endpoints

`GET` service instance or `GET` service binding when not found must generally return `404 Not Found` per the endpoint specification. `410` is reserved for specified delete cases and polling of asynchronous delete operations. Do not use `410` for catalog, update, or fetch simply because data is missing.

## 8. `410 Gone` on the `last_operation` Endpoint

`last_operation` has specific rules. When the platform polls an asynchronous delete operation, the broker can return `410 Gone` to state that the resource has been deleted and the platform should forget the resource.

Example of an ongoing deprovision:

1. The platform sends `DELETE /v2/service_instances/instance-42?...&accepts_incomplete=true`.
2. The broker returns `202 Accepted` along with an operation ID.
3. The platform calls `GET /v2/service_instances/instance-42/last_operation`.
4. Once the resource has been reclaimed, the broker can return `410 Gone` per the async delete polling rules.

For create or update operations, `410 Gone` on `last_operation` is not a valid response to signal completion. The platform may treat it as an invalid response and keep polling until it receives a valid state or polling times out.

For bindings, the polling endpoint is `/v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation`. `410` is only appropriate in the context of asynchronous unbinding, not for a binding being created.

## 9. Status Code Table by Endpoint

The table below summarizes the key statuses in OSB API v2.17. Codes outside the five primary ones are also noted where needed to understand broker decisions fully.

| Endpoint | Synchronous success | Asynchronous success | `410 Gone` | Notes |
|---|---|---|---|---|
| `GET /v2/catalog` | `200` | Not applicable | Not used | Body is the catalog |
| `PUT /v2/service_instances/{id}` provision | `201` when newly created; `200` when already provisioned with identical parameters per spec conditions | `202` | Not used for provision | `409` if same ID but different attributes |
| `PATCH /v2/service_instances/{id}` update | `200` | `202` | Not used | `422` if change unsupported or state disallowed |
| `DELETE /v2/service_instances/{id}` deprovision | `200` | `202` | `410` if instance does not exist | `200` body `{}`; `202` has optional operation |
| `PUT /v2/service_instances/{id}/service_bindings/{binding_id}` bind | `201` when newly created; `200` when binding already exists with identical parameters | `202` | Not used for bind | `409` if same ID but different parameters |
| `DELETE /v2/service_instances/{id}/service_bindings/{binding_id}` unbind | `200` | `202` | `410` if binding does not exist | `200` body `{}` |
| `GET .../last_operation` instance | `200` | Not applicable | Only for async delete | Body contains `state` |
| `GET .../service_bindings/{id}/last_operation` | `200` | Not applicable | Only for async unbind | Body contains `state` |
| `GET /v2/service_instances/{id}` | `200` | Not applicable | Not used | `404` if non-existent or provision still in progress |
| `GET /v2/service_instances/{id}/service_bindings/{binding_id}` | `200` | Not applicable | Not used | `404` if binding non-existent or bind still in progress |

`204` does not appear in the success column because the OSB API does not define it as a success response for these endpoints.

## 10. Provision: Distinguishing `200`, `201`, `202`, and `409`

Provision uses `PUT` because the platform pre-assigns the service instance identifier. The broker must handle idempotency by `instance_id` and request content.

| Scenario | Response |
|---|---|
| Instance newly created and completed synchronously | `201 Created` |
| Instance already exists, provision completed, and parameters match the request identically | `200 OK` in synchronous mode per specification conditions |
| Instance is currently being provisioned | `202 Accepted`, with the original operation when the request is resent |
| Same instance ID but different attributes | `409 Conflict` |
| Broker supports only async but request lacks `accepts_incomplete=true` | `422 Unprocessable Entity`, `error=AsyncRequired` |

Do not return `201` for a retried request if the instance was already created on a previous attempt. Also do not return `200` while the instance is still provisioning. If a request is repeated while the operation is still incomplete, return `202` and keep the original operation ID.

## 11. Update: `200` When Changes Are Applied, `202` When In Progress

Update uses `PATCH /v2/service_instances/{instance_id}`. When the broker has applied the changes or the request results in no state change, the synchronous response is `200 OK` with body `{}`.

If database resizing, data migration, or a plan change is being performed asynchronously, the broker returns `202 Accepted` when the request includes `accepts_incomplete=true`. The platform continues polling the instance's `last_operation`.

Update does not use `201 Created` because it does not create a new service instance. Nor does it use `204` simply because the response carries no data. If the request cannot be executed given the current state or the plan does not support the transition, return an error per the spec such as `422 Unprocessable Entity`, rather than pretending success.

When an asynchronous update fails, `last_operation` returns `200 OK` with a body state of `failed`; status `200` here means the status query succeeded, not that the business update succeeded. The distinction between the HTTP status and the `state` field is critical.

## 12. Bind: `201` New Creation, `200` Reuse, `202` Pending Completion

Binding can create credentials or grant access permissions. Therefore, a `201` or `200` response typically contains `credentials` and service-specific fields.

- Use `201 Created` if a new binding was created by the current request.
- Use `200 OK` if the binding already exists, is complete, and has parameters identical to the request; this case is only valid for synchronous operations.
- Use `202 Accepted` if the binding is being created asynchronously; the response must include the same operation ID when the request is resent and must not return credentials before completion.
- Use `409 Conflict` if the binding ID already exists or is being created but with different parameters.

After an async binding succeeds, the platform can fetch the binding if the broker advertises `bindings_retrievable=true`; credentials must be provided according to the contract for consumers to use the service.

## 13. Unbind and Deprovision: `200`, `202`, `410`

Both DELETE operations can complete synchronously or asynchronously.

### Unbind

- `200 OK`: binding has been deleted and permissions/credentials associated with the binding have been revoked.
- `202 Accepted`: unbind is in progress; the platform polls the binding's `last_operation`.
- `410 Gone`: binding does not exist.

### Deprovision

- `200 OK`: service instance has been deleted and resources created by the broker during provision have been reclaimed.
- `202 Accepted`: deprovision is in progress; the platform polls the instance's `last_operation`.
- `410 Gone`: instance does not exist.

For both DELETE operations, do not return `200` when the provider has only accepted the deletion command and has not finished if the broker cannot guarantee a synchronous result. In that case, use `202` if the platform accepts async. Do not return `204` instead of `200`.

## 14. Polling `last_operation`: HTTP `200` Does Not Mean Operation Succeeded

This is the most common source of confusion. The polling endpoint can return `200 OK` for all three states:

```json
{
  "state": "in progress",
  "description": "Initializing database"
}
```

```json
{
  "state": "succeeded",
  "description": "Database is ready"
}
```

```json
{
  "state": "failed",
  "description": "Provider rejected due to quota exhaustion"
}
```

HTTP `200` here only confirms that the broker successfully processed the status read request. The platform determines whether the operation succeeded or failed based on the JSON `state`.

| HTTP response | Body `state` | Meaning |
|---|---|---|
| `200` | `in progress` | Continue polling |
| `200` | `succeeded` | Stop polling, operation succeeded |
| `200` | `failed` | Stop polling, operation failed; orphan mitigation may be needed |
| `410` | No status body | Used only during async delete polling per spec conditions |
| `404` | Error | Polled instance/binding does not exist |

The broker should retain operation state long enough for the platform to query it again after receiving `succeeded` or `failed`. `Retry-After` can be used to guide polling intervals while the state is still `in progress`.

## 15. Error Responses and Non-Success Codes

In addition to the codes in the article title, several error codes are commonly encountered:

| HTTP status | Scenario | Meaning |
|---|---|---|
| `400 Bad Request` | Missing required fields, malformed body, or invalid request | Platform must fix the request |
| `401 Unauthorized` | Invalid authentication | Check broker/platform authentication credentials |
| `404 Not Found` | GET resource or polling non-existent resource per endpoint | Queried target not found |
| `409 Conflict` | Provision/bind with same ID but different attributes, or conflicting state per endpoint | Cannot apply request given current state |
| `422 Unprocessable Entity` | AsyncRequired, ConcurrencyError, unsupported plan/parameters | Request understood but cannot be processed under current conditions |
| `5xx` | Provider or broker encountered a server error | Server-side failure; classify retryability and resource impact |

The error body may include `error` and `description`. Certain fields like `instance_usable` and `update_repeatable` apply only to update/deprovision errors per the spec; do not add them to error responses of other operations.

## 16. Idempotency and Resent Requests

Status codes must reflect true state when the platform retries. The same request may be resent due to timeouts, lost responses, or client-layer retries.

Principles:

- First-time successful new provision: `201`.
- Resent provision when the instance is already complete with identical parameters: `200` per spec conditions.
- Resent provision while the instance is still running: `202` with the same operation ID.
- Resent bind when the binding is already complete with identical parameters: `200`.
- Resent bind while the binding is still being created: `202` with the same operation ID.
- Resent unbind/deprovision when the resource no longer exists: `410` per the DELETE endpoint.
- Never create credentials or provider resources a second time merely because an HTTP request was resent.

The broker must store request fingerprints, provider resource IDs, binding principals, and operation state. Status codes cannot replace idempotency logic; they merely report the outcome of that logic to the platform.

## 17. Orphan Mitigation When Responses Are Incorrect

The OSB API includes an orphan mitigation mechanism so the platform can clean up resources that may have been created by the broker when the request is deemed failed. This can occur when the broker returns an invalid status, a malformed response body, a request times out, or an async operation ends with `failed`.

For example, suppose the broker created a database but returned `204 No Content` for provision. The platform may treat the response as a failure and attempt to delete a resource it is unsure was successfully created. If the broker lacks idempotent handling and does not persist mappings, resources can be leaked.

To mitigate this:

- Return endpoint-accurate status codes.
- For `202`, return a valid body and a consistent operation ID on repeated requests.
- Do not return success before the provider reaches the required state.
- Persist instance/binding mappings to provider resources as early as possible.
- When an operation fails, store the state and `instance_usable`/`update_repeatable` details where allowed by the specification.
- Ensure DELETE can be retried and handles cases where the resource has already disappeared.

## 18. Example Response Mapping in Spring

In Spring Cloud Open Service Broker, the framework typically maps service implementation response models to OSB API HTTP statuses and bodies. Use the exact models and builders of the installed dependency version; do not force out-of-contract response statuses simply because a body is empty.

Conceptual example for a provision result:

```java
public Mono<CreateServiceInstanceResponse> provision(
        CreateServiceInstanceRequest request) {
    return provisionUseCase.execute(request)
            .map(result -> {
                if (result.inProgress()) {
                    return CreateServiceInstanceResponse.builder()
                            .async(true)
                            .operation(result.operationId())
                            .build();
                }

                return CreateServiceInstanceResponse.builder()
                        .dashboardUrl(result.dashboardUrl())
                        .build();
            });
}
```

The example above illustrates choosing a sync/async response model. The framework and response model determine the corresponding status based on the library version. Do not force HTTP 204 via a custom controller to bypass OSB response rules.

For synchronous update, build an empty success update response; for async, set `async=true` and the operation ID per the model. For synchronous successful DELETE, return the corresponding delete success response so the framework emits `200`, rather than using a generic empty HTTP `204` response.

## 19. Status Code Selection Checklist

Before finalizing a handler, answer:

1. Is the current endpoint GET catalog, provision, update, bind, unbind, deprovision, or polling?
2. Is the resource newly created, existing with identical content, modified, in progress, or already deleted?
3. Does the request include `accepts_incomplete=true`, and does the broker support async for this plan/operation?
4. If returning `202`, is the operation record durably persisted and does the response include the right operation ID?
5. If returning `200`, does the body match the endpoint's schema? For DELETE/update, is `{}` used when required by the specification?
6. If returning `201`, was a new resource actually created and does the response contain the required fields?
7. If returning `410`, is this a DELETE endpoint or an async delete polling endpoint in the proper context?
8. Are you about to return `204` just because no body is needed? If so, switch to the OSB-specified status.
9. Could a retried request create duplicate side effects or return a different operation ID?
10. Will the platform keep, forget, or poll the resource after this response?

## 20. Implementation Sequence for a Service Broker

When implementing `SPRING_CLOUD_SERVICE_BROKER` endpoints, you can follow this sequence:

1. Lock in the supported OSB API version and draft a response status table for each endpoint.
2. Separate business outcomes into `created`, `unchanged`, `updated`, `in progress`, `deleted`, `not found`, and `failed`.
3. Map those outcomes to contract-accurate statuses/bodies, without using a single generic response for all operations.
4. Implement `accepts_incomplete` and operation polling for supported async operations.
5. Ensure repeated requests return the right `200`, `201`, `202`, or `410` based on resource state and spec conditions.
6. Verify GET endpoints use `404` when not found; do not arbitrarily substitute `410`.
7. Do not emit `204 No Content` for OSB endpoints in the described flows.
8. Test response bodies alongside HTTP statuses, not status alone.
9. Test retries, timeouts, provider failures, orphan mitigation, and async polling.
10. Use contract tests against the platform or an OSB API test suite to detect incompatible responses.

Status codes are lifecycle control signals, not just HTTP details. When a broker properly uses `200`, `201`, `202`, and `410` per endpoint while avoiding out-of-contract `204` responses, the platform knows when a resource has been created, when to wait, when a deletion has reached its goal, and when to handle errors. This enables the service broker to interact consistently, retry safely, and minimize orphaned resources.

## References

- [Open Service Broker API Specification — v2.17](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md): sections on Catalog Management, Synchronous and Asynchronous Operations, Provisioning, Updating a Service Instance, Binding, Unbinding, Deprovisioning, and Orphan Mitigation.
- [Spring Cloud Open Service Broker Reference](https://docs.spring.io/spring-cloud-open-service-broker/docs/3.3.0/reference/): how the framework maps OSB API endpoints to service implementations and response models.
