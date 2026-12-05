# Endpoint Groups: catalog, service_instances, service_bindings, and last_operation

## 1. How the OSB API Organizes Endpoints

The Open Service Broker API (OSB API) is an HTTP/JSON contract between an application deployment platform and a service broker. The platform uses this contract to discover services, request the creation of a service instance, provide connection details to applications, and reclaim resources when they are no longer in use. In the `SPRING_CLOUD_SERVICE_BROKER` module, Spring Cloud Open Service Broker provides the infrastructure to build a broker conforming to this contract; the application remains responsible for implementing business logic and managing the actual resources.

Standard endpoints share the `/v2` prefix. Viewed by resource, they are divided into three major groups:

- **Catalog** describes the services and plans offered by the broker.
- **Service instances** manage the lifecycle of a service resource provisioned for a consumer.
- **Service bindings** manage the access information a consumer receives when using an instance.

The **last operation** endpoint sits under the service instance resource, allowing the platform to track lifecycle operations that the broker processes asynchronously.

```mermaid
flowchart TB
    Platform[Platform: Cloud Foundry or OSB client]
    Catalog[GET /v2/catalog]
    Instances[/v2/service_instances/{instance_id}]
    Bindings[/v2/service_instances/{instance_id}/service_bindings/{binding_id}]
    LastOp[/v2/service_instances/{instance_id}/last_operation]
    Broker[Service Broker]
    Platform --> Catalog
    Platform --> Instances
    Platform --> Bindings
    Platform --> LastOp
    Catalog --> Broker
    Instances --> Broker
    Bindings --> Broker
    LastOp --> Broker
```

The URLs in the diagram are relative paths from the broker base URL. For example, if the base URL is `https://broker.example.com`, the catalog is called at `https://broker.example.com/v2/catalog`.

## 2. General Request and Response Conventions

The OSB API uses HTTP methods to represent actions on resources. Requests and responses typically exchange JSON with `Content-Type: application/json` and `Accept: application/json`. Requests must carry the OSB API version used by the platform via the `X-Broker-API-Version` header.

Brokers are commonly protected with HTTP Basic Authentication. The platform sends the credentials configured when registering the broker; the broker must authenticate the request before processing it. Never write the `Authorization` header, passwords, or tokens to logs.

Notable headers include:

| Header | Purpose |
|---|---|
| `X-Broker-API-Version` | OSB API version the client wishes to use; the broker must verify compatibility. |
| `X-Broker-API-Originating-Identity` | Identity of the user or component initiating the request in platform-specific format. |
| `X-Broker-API-Request-Identity` | Request identifier provided by the platform, useful for logging and tracing when supported. |
| `Authorization` | Broker client credentials, typically configured using HTTP Basic Authentication. |

`X-Broker-API-Originating-Identity` is data forwarded by the platform. The broker should only trust this data once the request is authenticated and only use it according to defined policy. Never use this header as a substitute for authenticating the broker client.

IDs such as `service_id`, `plan_id`, `instance_id`, and `binding_id` are identifiers in the contract. They should remain stable throughout the resource lifecycle. Do not use display names of services, plans, organizations, or applications as IDs, because names can change and collide.

### 2.1. Common HTTP Status Codes

| HTTP Code | Common Meaning in the Broker |
|---|---|
| `200 OK` | Read request or synchronous operation completed successfully. |
| `201 Created` | A new resource or binding was created successfully. |
| `202 Accepted` | The broker accepted an asynchronous operation and will continue processing it. |
| `400 Bad Request` | Request is malformed or missing required protocol data. |
| `401 Unauthorized` | Missing or invalid authentication credentials. |
| `404 Not Found` | Requested endpoint or resource does not exist. |
| `409 Conflict` | Current state conflicts with the request, such as the same ID with different creation parameters. |
| `412 Precondition Failed` | Requested API version is not supported by the broker. |
| `422 Unprocessable Entity` | Request is structurally valid but cannot be executed under current rules or capabilities. |
| `410 Gone` | The instance or binding no longer exists under the semantics of the operation. |
| `500 Internal Server Error` | Unexpected error inside the broker. |
| `502` / `503` / `504` | Gateway error, dependency temporarily unavailable, or timeout, depending on where the failure occurred. |

OSB API error responses typically use JSON containing `error` and/or `description`. Returned content should be clear enough for the client to understand the error without exposing stack traces, SQL, credentials, or sensitive internal details.

## 3. The Catalog Endpoint: Service Discovery

### 3.1. Reading the Catalog

```http
GET /v2/catalog HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Accept: application/json
```

`GET /v2/catalog` allows the platform to discover the service definitions and plans advertised by the broker. This endpoint does not create resources and does not return a list of currently provisioned instances. It describes service offering capabilities at the moment the platform fetches the catalog.

A successful response has a top-level structure containing a `services` array. Each service definition typically includes fields such as:

- `id`: stable identifier of the service.
- `name`, `description`: display name and description.
- `bindable`: whether instances of the service can be bound.
- `plans`: list of plans belonging to the service.
- `tags`, `metadata`, `requires`: classification, metadata, and additional requirements, if any.
- Capability flags such as `plan_updateable`, `instances_retrievable`, or `bindings_retrievable` when the broker supports the corresponding API version capabilities.

Minimal example response:

```json
{
  "services": [
    {
      "id": "managed-database",
      "name": "Managed Database",
      "description": "Managed database service",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "small",
          "name": "Small",
          "description": "Basic tier for testing environments",
          "free": false
        }
      ]
    }
  ]
}
```

This is an illustrative example with many optional fields omitted. Service and plan IDs must remain stable after the platform has created instances based on them. Changing or deleting old IDs without a migration plan can prevent subsequent update, delete, and binding requests from routing properly.

### 3.2. The Catalog Is a Commitment of Capabilities

The platform uses the catalog to decide which operations it can expose to users. Therefore, a broker should only advertise `bindable: true` if it can handle binding; only advertise update or retrieval capabilities when the corresponding endpoints are genuinely implemented.

The catalog may be cached or refreshed on a schedule by the platform. If the broker modifies plans, it must account for existing instances still referencing legacy IDs. Discontinuing a plan for new instances does not mean the broker can forget how to manage instances already created under that plan.

## 4. The service_instances Endpoint Group

`service_instances` represents a service resource provisioned for a consumer. `{instance_id}` is the ID passed in the path by the platform and reused for subsequent operations. This endpoint group covers provisioning, updating, deprovisioning, instance retrieval if supported, and last operation.

| Action | Method and Path | Purpose |
|---|---|---|
| Provision | `PUT /v2/service_instances/{instance_id}` | Create an instance for a service and plan. |
| Update | `PATCH /v2/service_instances/{instance_id}` | Change the plan or updatable parameters. |
| Deprovision | `DELETE /v2/service_instances/{instance_id}` | Reclaim the instance and underlying resources. |
| Retrieve | `GET /v2/service_instances/{instance_id}` | Read instance state or details when advertised as supported by the broker. |
| Last operation | `GET /v2/service_instances/{instance_id}/last_operation` | Read progress of an asynchronous operation. |

### 4.1. Provisioning: PUT Service Instance

The platform sends `PUT` when it wants the broker to create an instance. The body contains the selected service and plan, along with the necessary context and parameters.

```http
PUT /v2/service_instances/inst-1001?accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Content-Type: application/json
Accept: application/json

{
  "service_id": "managed-database",
  "plan_id": "small",
  "organization_guid": "org-01",
  "space_guid": "space-01",
  "parameters": {
    "database_name": "orders"
  },
  "context": {
    "platform": "example-platform"
  }
}
```

Key fields:

- `service_id` and `plan_id` identify the requested service type and configuration.
- `organization_guid` and `space_guid` provide organization/space context if sent by the platform.
- `parameters` contains service- or plan-specific configuration; the broker must validate types, values, and usage permissions.
- `context` contains platform context. Its exact structure depends on the platform, so the broker should not assume every client sends the exact same set of fields.
- `accepts_incomplete` is a query parameter, not a JSON field. It indicates whether the client accepts asynchronous processing.

If synchronous creation succeeds, the broker returns `201 Created` and the response may include `dashboard_url` when the service provides a dashboard. If the broker needs to continue asynchronously and the client allowed it, the broker returns `202 Accepted`, typically with an `operation` string to distinguish the operation.

Synchronous response example:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "dashboard_url": "https://console.example.com/databases/inst-1001"
}
```

Asynchronous response example:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "provision-op-1001"
}
```

If the broker cannot complete synchronously while the client does not accept asynchronous processing, the broker must reject the request per OSB API rules (typically `422 Unprocessable Entity` with an appropriate error code such as `AsyncRequired`). Never return a fake success while the resource is not yet ready.

`PUT` carries creation semantics under a deterministic identifier. When the platform retries due to a timeout, the broker must recognize the existing `instance_id`. If the repeated request has the same meaning, the broker returns a consistent result; if it has the same ID but conflicting service, plan, or configuration, the broker returns an appropriate conflict error rather than creating a second resource.

### 4.2. Update: PATCH Service Instance

`PATCH` updates an existing instance. It is typically used when a user changes the plan or parameters that the broker permits to be updated. The broker must advertise the corresponding update capability in the catalog and validate the transition from the old configuration to the new configuration.

Example request:

```http
PATCH /v2/service_instances/inst-1001?accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "managed-database",
  "plan_id": "medium",
  "parameters": {
    "storage_gb": 100
  },
  "previous_values": {
    "plan_id": "small",
    "service_id": "managed-database",
    "organization_guid": "org-01",
    "space_guid": "space-01"
  }
}
```

`previous_values` provides pre-update data known to the platform, helping the broker validate the transition. The broker should not rely on this data as a replacement for internally persisted state; cross-check against the current instance record before executing.

Updates can complete synchronously or asynchronously depending on advertised capabilities and `accepts_incomplete`. A synchronous response is typically `200 OK`; if accepted for background processing, the response is `202 Accepted` with `operation`. If the plan does not support the transition, parameters are invalid, or the instance is not in a state allowing updates, the broker returns an appropriate error and preserves consistent state.

### 4.3. Deprovisioning: DELETE Service Instance

`DELETE` instructs the broker to reclaim the instance and resources created during provisioning. Unlike PUT/PATCH, `service_id` and `plan_id` are sent via query string so the broker can identify the associated service/plan.

```http
DELETE /v2/service_instances/inst-1001?service_id=managed-database&plan_id=medium&accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
```

If reclamation completes immediately, the broker returns a synchronous success response. If the operation takes time and the client accepts asynchronous processing, the broker can return `202 Accepted` with `operation`. The broker must handle retries safely: repeated delete requests must not accidentally delete other resources or trigger cascading errors. If the instance no longer exists, the response must follow OSB API semantics for an already reclaimed resource.

Before deletion, the broker must apply its policy for active bindings. Depending on service design, the broker may require unbinding first, revoke bindings via an internal workflow, or reject deprovisioning while consumers remain. The key requirement is keeping instance and binding state consistent, preventing credentials from remaining valid after the instance is deleted.

### 4.4. Retrieve Service Instance

Some OSB API versions support reading an instance via `GET /v2/service_instances/{instance_id}`. A broker should only provide and advertise this capability when the implementation fulfills the contract of the API version in use. When the platform relies on the `instances_retrievable` flag, the catalog and endpoint must agree.

The retrieve request's query string may contain `service_id` and `plan_id` to identify the resource. This endpoint serves to read back instance details, such as during platform synchronization or state recovery workflows. The response must not expose internal broker data or secrets.

## 5. The last_operation Endpoint: Tracking Asynchronous Processing

Provisioning, updating, or deprovisioning may require calling external systems and take longer than an HTTP timeout. The OSB API allows the broker to acknowledge receipt with `202 Accepted`, after which the platform polls status via:

```http
GET /v2/service_instances/{instance_id}/last_operation?service_id={service_id}&plan_id={plan_id}&operation={operation} HTTP/1.1
```

Key query parameters:

- `service_id` and `plan_id` identify the instance's service/plan.
- `operation` is the operation identifier returned by the broker in the asynchronous response, if present. The broker uses it to distinguish specific operations, especially when an instance undergoes multiple updates over time.

A successful response contains a `state` field with one of the protocol values `in progress`, `succeeded`, or `failed`; it may include `description` to explain progress or failure.

```json
{
  "state": "in progress",
  "description": "Creating database"
}
```

When completed:

```json
{
  "state": "succeeded",
  "description": "Database is ready"
}
```

When failed:

```json
{
  "state": "failed",
  "description": "Provider has insufficient quota"
}
```

`state` in the last operation response is a fixed set of protocol values. The broker may store richer internal states such as `PROVISIONING`, `WAITING_FOR_CAPACITY`, `ACTIVE`, or `DELETE_FAILED`, but must map them back to OSB API states. Do not return an internal enum value directly such as `WAITING_FOR_CAPACITY` in the `state` field.

Typical polling flow:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant DB as Broker database
    participant I as Infrastructure
    P->>B: PUT /service_instances/id?accepts_incomplete=true
    B->>DB: Save instance and operation IN_PROGRESS
    B-->>P: 202 Accepted + operation ID
    B->>I: Provision resource
    P->>B: GET /service_instances/id/last_operation?operation=...
    B->>DB: Read operation state
    DB-->>B: IN_PROGRESS
    B-->>P: state = in progress
    I-->>B: Creation finished
    B->>DB: Update operation SUCCEEDED, instance ACTIVE
    P->>B: GET /service_instances/id/last_operation?operation=...
    B->>DB: Read latest state
    DB-->>B: SUCCEEDED
    B-->>P: state = succeeded
```

The broker must persist operations durably so polling continues to work across process restarts or when subsequent requests are handled by another replica. Include timeouts, retries with backoff, handling for stuck operations, and logs tagged with `instance_id`, `operation`, and request identity. If the broker returns `202` but fails to persist the operation or cannot query its status, the platform will have no reliable way to know whether the resource is ready.

## 6. The service_bindings Endpoint Group

A service instance represents a shared resource; a binding represents a consumer granted permission to use that resource. One instance can have multiple bindings. Each binding has its own `{binding_id}` provided by the platform, enabling the broker to issue independent credentials and revoke access per consumer.

| Action | Method and Path | Purpose |
|---|---|---|
| Create binding | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Grant connection details or usage permissions to a consumer. |
| Delete binding | `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Revoke the binding and associated credentials. |
| Retrieve binding | `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Read binding details when advertised as supported by the broker. |

### 6.1. Create Binding

The platform calls `PUT` when an application or consumer needs to connect to an instance. The body identifies the service, plan, and consumer information.

```http
PUT /v2/service_instances/inst-1001/service_bindings/bind-app-01 HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "managed-database",
  "plan_id": "medium",
  "app_guid": "app-01",
  "bind_resource": {
    "app_guid": "app-01"
  },
  "parameters": {
    "access_role": "read-write"
  },
  "context": {
    "platform": "example-platform"
  }
}
```

Common fields:

- `service_id`, `plan_id`: service and plan of the instance being bound.
- `app_guid`: application identifier if the platform has an application concept.
- `bind_resource`: describes the consumer resource to bind; its shape depends on the service type and API capabilities.
- `parameters`: binding-specific parameters, such as access role or permission scope.
- `context`: platform context.

If successful, the broker typically returns `201 Created`. The response may contain `credentials` and service-specific fields such as `syslog_drain_url`, `route_service_url`, `volume_mounts`, or `endpoints` when appropriate.

Example response for a database:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "credentials": {
    "hostname": "db.internal.example",
    "port": 5432,
    "database": "orders",
    "username": "app_bind_01",
    "password": "<generated-secret>"
  }
}
```

Credentials should be generated per binding with the minimum permissions required. If two applications share an instance, each application should receive its own credentials so the broker can revoke one binding without affecting the other application. If the binding ID already exists, the broker must verify whether the request is equivalent to the existing binding; do not issue unintended new credentials or overwrite another consumer's permissions.

### 6.2. Delete Binding (Unbind)

The platform calls `DELETE` when a consumer no longer needs connection details. `service_id` and `plan_id` are passed via the query string:

```http
DELETE /v2/service_instances/inst-1001/service_bindings/bind-app-01?service_id=managed-database&plan_id=medium HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
```

The broker must revoke credentials or access permissions on the target system, mark the binding as revoked, and ensure the old credentials can no longer be used. Merely deleting the binding record in the broker's database without revoking permissions on the target system leaves an access vulnerability.

Unbind must be safe when the platform resends the request. If the binding has already been revoked, the broker needs to return a consistent result per OSB API semantics. Never delete credentials belonging to another binding or revoke a shared account outside the scope of the current binding.

### 6.3. Retrieve Binding

Some OSB API versions allow `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}` to read back a binding. This capability must be accurately advertised by the broker in the catalog, such as via `bindings_retrievable`, and only implemented when the response satisfies the requirements of the OSB API version supported by the broker.

Credential data must be handled with particular care. Retrieval must not accidentally return expired secrets, credentials belonging to another binding, or internal data not meant for the platform. If the broker does not support retrieval, do not advertise this capability and return a contract-compliant error when the endpoint is called.

## 7. Relationships Between Instance, Binding, and Operation

The three resource groups have related yet distinct lifecycles:

| Component | Identifier | Lifecycle | Key Data |
|---|---|---|---|
| Service instance | `instance_id` | Provision → Update → Deprovision | Service, plan, consumer context, status, and actual resource ID. |
| Service binding | `binding_id` combined with `instance_id` | Bind → Unbind | Consumer, credential reference, permission scope, and revocation status. |
| Operation | Broker-defined `operation` | Accepted → In progress → Succeeded/Failed | Operation type, progress, timestamps, errors, and associated instance. |

For example, a database instance can be bound by two applications. When application A unbinds, the broker revokes only A's credentials. The instance remains active and application B's binding stays valid. When the platform deprovisions the instance, the broker executes its policy to handle all remaining bindings before reclaiming the database.

```mermaid
flowchart TD
    Instance[Service instance: inst-1001]
    BindingA[Binding: bind-app-A]
    BindingB[Binding: bind-app-B]
    CredentialA[Dedicated credential A]
    CredentialB[Dedicated credential B]
    Operation[Operation: provision/update/delete]
    Instance --> BindingA --> CredentialA
    Instance --> BindingB --> CredentialB
    Instance --> Operation
```

In the storage model, the broker should enforce a unique key on `instance_id` and on the `(instance_id, binding_id)` pair, while storing operations separately to support retries and polling. Do not keep state solely in the memory of a single controller or process, because the application may restart or run multiple replicas.

## 8. Idempotency and Endpoint Error Handling

The platform may resend requests when responses are lost, connections drop, or timeouts occur. Therefore, idempotency is a cross-cutting requirement across all endpoint groups.

- **Catalog:** GET does not mutate state; identical requests should return a consistent catalog within the same configuration version.
- **Provision:** the same `instance_id` and equivalent semantic content must be recognized as a repeated request; do not create another instance.
- **Update:** check current state and pre-update data so the same change is not applied in a way that causes repeated side effects.
- **Deprovision:** retries must not accidentally delete other resources or fail solely because the previous call already completed deletion.
- **Bind:** the same instance/binding ID pair must map to a single binding; do not generate multiple unintended credentials.
- **Unbind:** retries must continue bringing the binding to a revoked state without affecting other bindings.
- **Last operation:** read-only query of the corresponding operation's status; must not re-trigger resource creation or deletion.

When handling errors, the broker needs to distinguish authentication failures, protocol version errors, invalid requests, state conflicts, and transient infrastructure errors. Transient errors can be retried with backoff; data or access errors must be returned clearly so the platform or operator can resolve the root cause. Do not return `500` for every error, as doing so makes it hard for clients to decide whether to retry.

## 9. Checklist When Implementing Endpoints

1. Verify every endpoint uses the `/v2` prefix, HTTP methods, path variables, query parameters, and headers required by the chosen OSB API version.
2. Protect endpoints with HTTPS and broker client authentication; never log credentials.
3. Keep service ID, plan ID, instance ID, and binding ID stable throughout the resource lifecycle.
4. Synchronize the catalog with actual capabilities: bindable, updateable, and retrieval capabilities.
5. Validate `service_id`, `plan_id`, `parameters`, `context`, and consumer identifiers before operating on resources.
6. Return accurate HTTP codes and response structures; never leak stack traces or credentials in errors.
7. Support idempotency for create, update, delete, bind, and unbind.
8. Persist operations durably for asynchronous processing; map internal states to `in progress`, `succeeded`, or `failed` in last operation.
9. Issue per-binding credentials with least-privilege scope and revoke them upon unbind.
10. Test repeated requests, timeouts, infrastructure failures, missing instances, missing bindings, and unsupported API versions.

Understanding endpoints by resource group enables developers to trace a request accurately from the moment the platform reads the catalog until the instance is created, the application receives a binding, and the resource is reclaimed. This forms the foundation for implementing a Spring Cloud service broker with a consistent protocol, durable state, and resilience against retries or long-running operations.
