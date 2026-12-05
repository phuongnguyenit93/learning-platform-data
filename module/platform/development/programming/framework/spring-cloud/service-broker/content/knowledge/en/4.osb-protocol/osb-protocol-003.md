# HTTP Methods, Resource Paths, Query Parameters, and JSON Bodies

The Open Service Broker API (OSB API) defines HTTP(S) communication between a cloud platform and a service broker. Each request consists of four parts with distinct roles: the **HTTP method** specifies the action, the **path** identifies the resource, **query parameters** provide processing options or extra context for the operation, and the **JSON body** carries the business payload to process. HTTP headers transmit the protocol version, authentication credentials, and request metadata.

In Spring Cloud Service Broker, the library's controllers receive OSB requests, map the path, query, headers, and JSON into the corresponding request models, and invoke the service interfaces. When implementing a broker, understanding the exact placement of each piece of data prevents errors such as putting `service_id` in the path, sending `accepts_incomplete` in the JSON body, or passing credentials in the query string.

## 1. Overall Structure of an OSB Request

A request can be visualized as follows:

```text
HTTP_METHOD /v2/{resource}/{resource_id}?option=value
Host: broker.example.com
X-Broker-API-Version: 2.16
Authorization: Basic <credentials>
Content-Type: application/json

{
  "service_id": "postgresql",
  "plan_id": "standard",
  "parameters": {
    "storage_gb": 20
  }
}
```

Each component answers a specific question:

| Component | Role | Example |
|---|---|---|
| HTTP method | What action is being performed on the resource? | `PUT`, `GET`, `PATCH`, `DELETE` |
| Path | Which resource or operation is targeted? | `/v2/service_instances/instance-123` |
| Query parameter | Are there processing options or supplementary identifiers? | `accepts_incomplete=true` |
| JSON body | What business data does the broker need to receive? | `service_id`, `plan_id`, `parameters` |
| HTTP header | What are the API version, authentication, and per-request metadata? | `X-Broker-API-Version` |

Not every request has all five parts. For example, `GET /v2/catalog` does not need a JSON body; `DELETE` requests typically pass `service_id` and `plan_id` via the query string; and provision requests require a JSON body to specify the service and plan to create.

```mermaid
flowchart TD
    REQ[HTTP request from Platform]
    METHOD[Method\nGET / PUT / PATCH / DELETE]
    PATH[Path\nresource and ID]
    QUERY[Query\naccepts_incomplete, service_id, plan_id, operation]
    HEADER[Headers\nAPI version, auth, content type]
    BODY[JSON body\nservice, plan, context, parameters]
    ROUTER[OSB controller / request mapping]
    MODEL[Request model]
    SERVICE[Broker service and use case]

    REQ --> METHOD
    REQ --> PATH
    REQ --> QUERY
    REQ --> HEADER
    REQ --> BODY
    METHOD --> ROUTER
    PATH --> ROUTER
    QUERY --> MODEL
    HEADER --> ROUTER
    BODY --> MODEL
    ROUTER --> MODEL --> SERVICE
```

## 2. HTTP Methods and Their Meaning in the OSB Lifecycle

The OSB API uses HTTP methods according to resource semantics. `PUT` creates an instance or binding at a URI whose ID is specified by the platform; `PATCH` updates an instance; `GET` reads the catalog, an instance, a binding, or an operation status; `DELETE` revokes a binding or instance.

| Method | Endpoint | Operation | Has JSON Request Body? |
|---|---|---|---|
| `GET` | `/v2/catalog` | Fetch the service and plan catalog | No |
| `PUT` | `/v2/service_instances/{instance_id}` | Provision a service instance | Yes |
| `GET` | `/v2/service_instances/{instance_id}` | Fetch a service instance if the catalog advertises the capability | No |
| `PATCH` | `/v2/service_instances/{instance_id}` | Update an instance's plan or parameters | Yes |
| `DELETE` | `/v2/service_instances/{instance_id}` | Deprovision a service instance | No |
| `GET` | `/v2/service_instances/{instance_id}/last_operation` | Poll the status of provision, update, or deprovision | No |
| `PUT` | `/v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Create a service binding | Yes |
| `GET` | `/v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Fetch a binding if the catalog advertises the capability | No |
| `DELETE` | `/v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Unbind and revoke access permissions | No |
| `GET` | `/v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation` | Poll the status of bind or unbind | No |

### 2.1. PUT to Create Instances and Bindings

The platform selects the ID before sending the request. Thus, the URI already identifies the resource the broker needs to create:

```http
PUT /v2/service_instances/instance-7f31
Content-Type: application/json

{
  "service_id": "postgresql",
  "plan_id": "standard"
}
```

`PUT` is idempotent in HTTP semantics: resending the same request to the same URI must not create another instance. However, the broker must still verify whether a repeated request matches the semantics of the existing resource. If the ID already exists with conflicting attributes, the broker returns `409 Conflict` per OSB rules.

Creating a binding also uses `PUT`, with the URI containing both `instance_id` and `binding_id`. These two IDs identify which instance the binding belongs to and allow the broker to look up the binding during subsequent unbind or fetch operations.

### 2.2. PATCH to Update an Instance

OSB uses `PATCH /v2/service_instances/{instance_id}` for update operations. The request describes only the information to change, such as a new plan or new parameters. If `plan_id` is absent from the body, the broker must not change the instance's plan for that request.

```http
PATCH /v2/service_instances/instance-7f31?accepts_incomplete=true
Content-Type: application/json

{
  "service_id": "postgresql",
  "plan_id": "production",
  "parameters": {
    "storage_gb": 100
  },
  "previous_values": {
    "plan_id": "standard"
  }
}
```

`previous_values` provides pre-update information so the broker can cross-check and execute the transition. The broker must verify whether the catalog advertises support for the plan change and determine which parameters are actually requested to be changed.

### 2.3. GET to Read Resources and Status

`GET` produces no business side effects. The catalog is retrieved via `GET /v2/catalog`; instances and bindings are fetched only when the service offering advertises `instances_retrievable=true` or `bindings_retrievable=true`.

The two `last_operation` endpoints also use `GET`. They do not re-execute provision or bind; instead, they return the operation status recorded by the broker. When the state is `in progress`, the platform continues polling; `succeeded` or `failed` terminates the polling loop.

### 2.4. DELETE to Unbind and Deprovision

`DELETE` reclaims the resource identified by the path. Deleting a binding revokes the credentials, account, or access permissions for that binding; deleting an instance reclaims the resources created during provisioning.

The platform must delete an instance's bindings before deprovisioning the instance. OSB does not mandate what a broker must do if bindings still exist when receiving a deprovision request, so the broker should check state and return an appropriate error when safe deletion is not possible.

## 3. Paths and Resource Identifiers

The path answers which resource the broker is operating on. Placeholders in the specification are often written as `:instance_id` and `:binding_id`; when sending an actual request, replace placeholders with concrete ID values.

```text
/v2/service_instances/{instance_id}
/v2/service_instances/{instance_id}/service_bindings/{binding_id}
```

`instance_id` is the service instance identifier generated by the platform and must be a non-empty, globally unique string per OSB requirements. `binding_id` identifies a binding within the scope of its instance and must also be a non-empty, unique string. The broker stores these IDs to associate them with the actual resources at the provider.

Example:

```text
/v2/service_instances/inst-7f31
/v2/service_instances/inst-7f31/service_bindings/bind-a902
```

In the example above, `inst-7f31` identifies the provisioned database; `bind-a902` identifies the dedicated access created on that database. Do not use `service_id` or `plan_id` in place of `instance_id`: services and plans are catalog metadata, whereas an instance is a concrete provisioned resource.

### 3.1. Path Segment Encoding Rules

OSB recommends using only unreserved characters per RFC 3986 for identifiers: letters, digits, hyphens, periods, underscores, and tildes. If an ID contains other characters, the client must percent-encode them before placing them in the URL.

For example, spaces are encoded as `%20`; a `/` character inside an ID must be encoded as `%2F` so it is not interpreted as a path separator. In practice, prefer UUIDs or opaque strings containing only URL-safe characters. Do not parse or interpret internal structure inside platform-provided IDs.

IDs must remain stable throughout the entire instance/binding lifecycle. When receiving a request, the broker must validate the exact relationship between `instance_id` and `binding_id`; never look up a binding solely by `binding_id` while ignoring its parent instance.

## 4. Query Parameters: Request Options and Context

Query parameters appear after `?`, with key-value pairs separated by `&`. OSB uses the query string to pass processing control options or supplementary service and plan IDs for certain endpoints.

| Query Parameter | Type | Common Endpoints | Meaning |
|---|---|---|---|
| `accepts_incomplete` | Boolean | Provision, update, bind, unbind, deprovision | Whether the platform and client accept asynchronous operations |
| `service_id` | String | Fetch, unbind, deprovision, last operation | ID of the associated service offering |
| `plan_id` | String | Fetch, unbind, deprovision, last operation | ID of the associated plan |
| `operation` | String | Last operation | Operation ID returned by the broker in an asynchronous response |

### 4.1. accepts_incomplete

`accepts_incomplete=true` indicates that the platform can accept the operation continuing to run after the initial HTTP request completes. This is a query parameter, not a JSON body field.

Example:

```http
PUT /v2/service_instances/inst-7f31?accepts_incomplete=true
```

If the broker can only complete the operation asynchronously and the request did not send `accepts_incomplete=true`, the broker must return `422 Unprocessable Entity` with the `AsyncRequired` error code. If the request accepts asynchronous processing and the broker executes the operation that way, the broker returns `202 Accepted`; the platform subsequently polls the corresponding `last_operation` endpoint.

`accepts_incomplete=true` does not force the broker to run asynchronously. If the broker completes the operation immediately during the request, it may still return a synchronous response. The query parameter only expresses what the client is willing to accept.

### 4.2. service_id and plan_id in the Query String

For `DELETE` instance and `DELETE` binding operations, `service_id` and `plan_id` are required query parameters. These two values help the broker identify the offering and plan associated with the resource being reclaimed.

Deprovision example:

```http
DELETE /v2/service_instances/inst-7f31?service_id=postgresql&plan_id=standard&accepts_incomplete=true
```

Unbind example:

```http
DELETE /v2/service_instances/inst-7f31/service_bindings/bind-a902?service_id=postgresql&plan_id=standard&accepts_incomplete=true
```

On the fetch instance, fetch binding, and poll last operation endpoints, `service_id`/`plan_id` serve as helpful hints for the broker; the specification recommends that the platform send them when available. Distinguish each endpoint's exact requirements instead of applying one blanket rule to every request.

### 4.3. operation When Polling

When the broker returns `202 Accepted`, the response may include an `operation` field identifying the running operation. The platform must send this exact value back in the `operation` query parameter of subsequent polling requests. The value must be URL-encoded.

Example:

```http
GET /v2/service_instances/inst-7f31/last_operation?service_id=postgresql&plan_id=standard&operation=provision%3Ajob-92
```

If the broker does not return `operation`, distinguishing multiple asynchronous operations on the same resource is limited; the broker and platform must follow OSB's operation sequencing rules. Therefore, the broker should generate a stable operation ID and store it alongside the resource, operation type, and status.

## 5. JSON Body: Business Data for the Operation

The JSON body is used on requests that send data to create or modify resources. Core OSB body fields follow a standard structure; `parameters` is a service/plan-specific object and should be described by a catalog schema when appropriate.

### 5.1. Instance Provision Body

`PUT /v2/service_instances/{instance_id}` requires `service_id` and `plan_id` in the body. `parameters` holds user-selected configuration; `context` holds platform-specific details; `maintenance_info` may carry the maintenance version advertised by the catalog.

```json
{
  "service_id": "postgresql",
  "plan_id": "standard",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-82",
    "space_guid": "space-31"
  },
  "organization_guid": "org-82",
  "space_guid": "space-31",
  "parameters": {
    "storage_gb": 20,
    "high_availability": false
  }
}
```

`organization_guid` and `space_guid` are legacy fields marked deprecated in favor of `context`; in the current specification's provision request schema, these two fields remain marked required for backward compatibility. Accordingly, the example sends both `context` and the two legacy fields. When supporting multiple OSB versions, the broker must follow the negotiated API version and platform profile.

### 5.2. Instance Update Body

`PATCH /v2/service_instances/{instance_id}` requires `service_id`; `plan_id` is only present when changing the plan. `previous_values` describes the prior state. `parameters` should contain only the values the user actually requests to change; if the `parameters` field is absent, the broker must not modify the instance's parameters for this request.

```json
{
  "service_id": "postgresql",
  "plan_id": "production",
  "parameters": {
    "storage_gb": 100
  },
  "previous_values": {
    "plan_id": "standard"
  },
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-82",
    "space_guid": "space-31"
  }
}
```

The broker must check whether the new plan supports upgrading or downgrading from the old plan. Not every pair of plans can transition. If the operation is unsupported or cannot yet be performed in the current state, the broker returns an appropriate error and does not apply partial changes outside protocol rules.

### 5.3. Create Binding Body

`PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` requires `service_id` and `plan_id`. `bind_resource` carries platform information about the consumer or route; `parameters` holds binding-specific options.

```json
{
  "service_id": "postgresql",
  "plan_id": "standard",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-82",
    "space_guid": "space-31"
  },
  "bind_resource": {
    "app_guid": "app-orders-17"
  },
  "parameters": {
    "role": "read-write"
  }
}
```

Top-level `app_guid` is a deprecated field; for newer requests, application details should reside in `bind_resource.app_guid`. `bind_resource` may contain `route` for route services. The broker must validate consumer data and grant permissions only within the requested scope.

### 5.4. Response Bodies

Response bodies are also JSON, with structure varying by operation:

| Operation | Synchronous Success | Asynchronous Success |
|---|---|---|
| Provision | `201 Created`, may include `dashboard_url` | `202 Accepted`, may include `operation` |
| Update | `200 OK` | `202 Accepted`, may include `operation` |
| Bind | `201 Created` and binding info such as `credentials` | `202 Accepted`, may include `operation`; credentials not yet returned |
| Unbind | `200 OK`, body `{}` | `202 Accepted`, may include `operation` |
| Deprovision | `200 OK`, body `{}` | `202 Accepted`, may include `operation` |
| Last operation | `200 OK` and `state` | No 202 status for polling; body reports `in progress`, `succeeded`, or `failed` |

When a binding is created asynchronously, the broker does not return credentials in the `202` response. After polling yields `succeeded`, the platform can call the fetch binding endpoint—if the catalog declares `bindings_retrievable=true`—to obtain credentials or required binding info.

## 6. HTTP Headers and Authentication

Headers are HTTP protocol metadata, not query parameters or JSON body fields. OSB defines several important headers:

| Header | Required? | Meaning |
|---|---|---|
| `X-Broker-API-Version` | Yes | OSB API version used by the platform |
| `Authorization` | Yes by default unless an out-of-band auth agreement exists | Platform credentials sent to the broker; defaults to HTTP Basic Authentication |
| `Content-Type: application/json` | Should be present when request/response has a body | Declares JSON format |
| `X-Broker-API-Originating-Identity` | Platform-dependent | Identity of the user initiating the operation, used for auditing or authorization |
| `X-Broker-API-Request-Identity` | Platform-dependent | Request identifier for tracing across components |
| `Retry-After` | Broker may return during polling | Suggested duration for the platform to wait before the next poll |

`X-Broker-API-Version` must be present in OSB requests from the platform to the broker. The broker needs to verify that the sent version is within its supported range; if unsupported, it can return `412 Precondition Failed` per the specification. Do not infer the API version solely from the `/v2` path: the path denotes the major version, while the header conveys the exact version.

Unless another authentication mechanism is agreed upon, the platform uses HTTP Basic Authentication in the `Authorization` header on every request. Communication should be protected with TLS. A cURL example using `--user` to keep credentials out of the URL:

```bash
curl --request GET \
  "https://broker.example.com/v2/catalog" \
  --user "$BROKER_USERNAME:$BROKER_PASSWORD" \
  --header "X-Broker-API-Version: 2.16" \
  --header "Accept: application/json"
```

Never place usernames/passwords, tokens, or credentials in the path or query string. URLs can appear in access logs, proxy logs, browser history, and telemetry. Also avoid logging the `Authorization` value or secrets in application logs.

## 7. Complete Request Examples

### 7.1. Provisioning a PostgreSQL Instance

```bash
curl --request PUT \
  "https://broker.example.com/v2/service_instances/inst-7f31?accepts_incomplete=true" \
  --user "$BROKER_USERNAME:$BROKER_PASSWORD" \
  --header "X-Broker-API-Version: 2.16" \
  --header "Content-Type: application/json" \
  --data '{
    "service_id": "postgresql",
    "plan_id": "standard",
    "context": {
      "platform": "cloudfoundry",
      "organization_guid": "org-82",
      "space_guid": "space-31"
    },
    "organization_guid": "org-82",
    "space_guid": "space-31",
    "parameters": {
      "storage_gb": 20
    }
  }'
```

In this request:

- `PUT` requests instance creation.
- `inst-7f31` is the ID in the path.
- `accepts_incomplete=true` is in the query string to allow the broker to return an asynchronous result.
- `service_id`, `plan_id`, `context`, and `parameters` are in the JSON body.
- `X-Broker-API-Version` and `Authorization` are in the HTTP headers.

If the broker returns `202 Accepted` with `operation` set to `provision-job-92`, the platform polls:

```http
GET /v2/service_instances/inst-7f31/last_operation?service_id=postgresql&plan_id=standard&operation=provision-job-92
X-Broker-API-Version: 2.16
```

The polling response might be:

```json
{
  "state": "in progress",
  "description": "Creating PostgreSQL database"
}
```

When the broker returns `state: succeeded` or `state: failed`, the platform stops polling. If the operation ID contains special characters, the client must URL-encode the `operation` query value.

### 7.2. Creating a Binding for an Application

```bash
curl --request PUT \
  "https://broker.example.com/v2/service_instances/inst-7f31/service_bindings/bind-a902?accepts_incomplete=true" \
  --user "$BROKER_USERNAME:$BROKER_PASSWORD" \
  --header "X-Broker-API-Version: 2.16" \
  --header "Content-Type: application/json" \
  --data '{
    "service_id": "postgresql",
    "plan_id": "standard",
    "bind_resource": {
      "app_guid": "app-orders-17"
    },
    "parameters": {
      "role": "read-write"
    }
  }'
```

If the operation completes immediately, the broker can return `201 Created` with `credentials`. If it returns `202 Accepted`, the broker returns an operation ID so the platform can poll the binding's last operation endpoint. After the binding succeeds, the platform fetches the binding if the `bindings_retrievable` capability is advertised.

### 7.3. Unbinding and Deprovisioning

Unbind:

```http
DELETE /v2/service_instances/inst-7f31/service_bindings/bind-a902?service_id=postgresql&plan_id=standard&accepts_incomplete=true
X-Broker-API-Version: 2.16
```

Deprovision:

```http
DELETE /v2/service_instances/inst-7f31?service_id=postgresql&plan_id=standard&accepts_incomplete=true
X-Broker-API-Version: 2.16
```

Neither request needs a JSON body. The path identifies the binding or instance to delete; the query identifies the associated service and plan while permitting asynchronous processing. The platform sends unbind first, and only then deprovisions the instance.

## 8. HTTP Status Codes and Error Bodies

The HTTP status code indicates whether a request was accepted, completed, or rejected. Do not inspect only the response body to infer success.

| Status | Common Meaning in OSB |
|---|---|
| `200 OK` | Read succeeded; update completed; unbind or deprovision completed; provision/bind may return 200 when the resource already exists with identical content and the operation is synchronous |
| `201 Created` | Provision or binding was created successfully |
| `202 Accepted` | Operation is running asynchronously; polling last operation is required |
| `400 Bad Request` | Request is missing required fields, has invalid JSON, or has invalid data |
| `401 Unauthorized` | Authentication failed |
| `404 Not Found` | Resource does not exist or fetch endpoint cannot find the resource |
| `409 Conflict` | ID already exists but creation request has conflicting attributes |
| `410 Gone` | Instance or binding no longer exists during delete; in some delete polling flows, the platform may also treat this as completed |
| `412 Precondition Failed` | API version requested by the client is not supported by the broker |
| `422 Unprocessable Entity` | Operation requires async but the client does not accept it, concurrency conflict, or request cannot be executed in the current state |
| `5xx` | Error on the broker side or dependent systems |

Error responses are typically JSON:

```json
{
  "error": "AsyncRequired",
  "description": "This service plan requires the client to support asynchronous operations."
}
```

Several error codes are explicitly defined by OSB:

| Error Code | When Used |
|---|---|
| `AsyncRequired` | The broker can only complete the operation asynchronously, but the request did not send `accepts_incomplete=true` |
| `ConcurrencyError` | The broker cannot process the request because another operation is currently modifying the same resource |
| `RequiresApp` | The broker requires `app_guid`, but the binding request did not provide application info |
| `MaintenanceInfoConflict` | `maintenance_info.version` in the request does not match the current catalog |

For `4xx` errors, the broker must ensure the resource is not semantically modified by the rejected request, unless the specification states otherwise. For `5xx` errors, the broker should try to keep state unchanged; however, if the provider already executed side effects before the connection failed, the broker needs operation records and a reconciliation mechanism to resolve uncertain outcomes.

## 9. Request Design and Data Handling Rules

### 9.1. Put the Right Data in the Right Place

| Data | Correct Location | Reason |
|---|---|---|
| `instance_id`, `binding_id` | Path | Identifies the target resource |
| `accepts_incomplete` | Query | Controls whether the request allows asynchronous processing |
| `service_id`, `plan_id` | JSON body in provision/update/bind; query in delete and some fetch/poll requests | Depends on each endpoint's definition |
| `parameters`, `context`, `bind_resource`, `previous_values` | JSON body | Business data and context for the operation |
| `X-Broker-API-Version` | Header | Protocol version used by the client |
| `Authorization` | Header | Platform authentication |
| `operation` | Query of last operation | Correlates asynchronous operations |

Do not arbitrarily move fields between locations, because identical field names do not mean every endpoint accepts them in the same place. For example, `service_id` belongs in the JSON body for provision, but in the query string for deprovision.

### 9.2. Validating the JSON Body

The broker should validate requests across multiple layers:

1. Verify valid JSON and appropriate `Content-Type`.
2. Check endpoint-required fields such as `service_id` and `plan_id`.
3. Verify that the service and plan IDs exist in the catalog.
4. Validate `parameters` against the plan's schema and business rules.
5. Validate `context` and `bind_resource` against the registered platform.
6. Check current state, permissions, and any running operations.

Do not treat `parameters` as a fixed OSB structure. It is a service-specific object whose schema and handling are defined by the broker. Conversely, protocol fields such as `service_id`, `plan_id`, `previous_values`, and `bind_resource` have standard semantics and must be handled per the specification.

### 9.3. Idempotency and Repeated Requests

The platform may resend requests due to timeouts or dropped connections. The broker should store a request fingerprint alongside the resource ID and operation ID to recognize retries:

- Same `instance_id`, same service/plan/parameters, and provisioning already completed: return the appropriate response for an existing resource.
- Same `instance_id` but body differs from the existing resource: return `409 Conflict`.
- Same `binding_id` and same instance with an equivalent request: return the result matching the existing binding.
- Same `binding_id` but request has conflicting consumer or parameters: reject rather than altering previously granted permissions.
- Request resent while the operation is still running: return `202 Accepted` with the same operation ID as required by OSB.

When running multiple replicas, checking IDs and writing state must be atomic, typically via unique constraints or database transactions. Checking in code first and inserting afterward allows two concurrent requests to pass the check and create duplicate resources.

### 9.4. Avoiding Exposure of Sensitive Data

Never place passwords, tokens, connection URIs containing credentials, or secrets in paths or query strings. Query strings are often recorded in access logs and monitoring systems. Credentials should appear only in binding response bodies or be referenced through a secret store by broker design; always protect responses with TLS and authentication.

## 10. Mapping HTTP Requests in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides controllers and request models to map the OSB protocol. The application focuses on implementing service interfaces rather than manually parsing every URL and JSON payload.

| HTTP Request | Typical Request Model | Service Interface |
|---|---|---|
| `GET /v2/catalog` | No business request body | `CatalogService` |
| `PUT /v2/service_instances/{id}` | `CreateServiceInstanceRequest` | `ServiceInstanceService` |
| `PATCH /v2/service_instances/{id}` | `UpdateServiceInstanceRequest` | `ServiceInstanceService` |
| `DELETE /v2/service_instances/{id}` | `DeleteServiceInstanceRequest` | `ServiceInstanceService` |
| `GET /v2/service_instances/{id}/last_operation` | `GetLastServiceOperationRequest` | `ServiceInstanceService` |
| `PUT /v2/service_instances/{id}/service_bindings/{bindingId}` | `CreateServiceInstanceBindingRequest` | `ServiceInstanceBindingService` |
| `DELETE /v2/service_instances/{id}/service_bindings/{bindingId}` | `DeleteServiceInstanceBindingRequest` | `ServiceInstanceBindingService` |
| `GET .../service_bindings/{bindingId}/last_operation` | `GetLastServiceBindingOperationRequest` | `ServiceInstanceBindingService` |

The library's controllers receive HTTP requests, convert path/query/body into models, and construct HTTP responses. When checking exact mapping details or specific versions, consult the API docs of the exact Spring Cloud Open Service Broker version in use, as Java field names, constructors, and default methods may vary across versions.

## 11. Common Mistakes When Building a Client or Broker

| Mistake | Consequence | Fix |
|---|---|---|
| Using `PUT` to update an instance | Wrong HTTP method for the update endpoint | Use `PATCH` |
| Sending `accepts_incomplete` in the JSON body | Broker does not receive the standard query option | Put it in the query string |
| Placing `instance_id` in JSON instead of the path | Does not match OSB routes | Put the ID in the path segment |
| Putting `service_id` in the path | Invalid endpoint structure | Put it in the body or query depending on the endpoint |
| Sending `parameters` in the query string | Loses object structure and risks exposing data | Send it in the JSON body |
| Sending a body with `GET` or `DELETE` as a custom convention | Causes discrepancies across HTTP clients, proxies, and servers | Follow the endpoint schema; DELETE uses query and path per spec |
| Omitting `X-Broker-API-Version` | Request fails mandatory header compliance | Send a version supported by both sides |
| Treating `202 Accepted` as completed | Platform may issue credentials or delete resources prematurely | Poll last operation until a terminal state |
| Not encoding IDs or `operation` | URL is parsed incorrectly when special characters exist | Percent-encode path segments and query values |
| Putting credentials in the URL | Secrets appear in logs and telemetry | Use the Authorization header and protected response bodies |

## 12. Checklist for Reading and Implementing an OSB Request

- [ ] Identify the correct HTTP method for the operation: `PUT`, `PATCH`, `GET`, or `DELETE`.
- [ ] Identify the exact path and instance/binding IDs.
- [ ] Check which query parameters apply to that endpoint, especially `accepts_incomplete`.
- [ ] Place `service_id` and `plan_id` in the JSON body or query string according to the endpoint.
- [ ] Validate the JSON body, `Content-Type`, and parameter schema.
- [ ] Send `X-Broker-API-Version` and authentication headers.
- [ ] Handle HTTP status codes, error codes, and response bodies properly.
- [ ] When receiving `202 Accepted`, store the operation ID and poll the appropriate endpoint.
- [ ] URL-encode path IDs and query values when needed.
- [ ] Never leave credentials in URLs, logs, or error messages.

## 13. References

- [Open Service Broker API Specification — cloudfoundry/servicebroker](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md)
- [Open Service Broker API — Repository and Releases](https://github.com/cloudfoundry/servicebroker)
- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986)
- [Spring Cloud Open Service Broker — Reference Guide](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/)

Header examples in this article use `X-Broker-API-Version: 2.16` for illustration. In real integrations, the platform and broker must use an API version supported by both sides; the broker must validate the header rather than assuming every client uses the same version.
