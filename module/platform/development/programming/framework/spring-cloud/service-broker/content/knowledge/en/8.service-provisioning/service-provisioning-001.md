# `PUT /v2/service_instances/{instance_id}` and the Provisioning Contract

## Role of the Provision Request

In the Open Service Broker API (OSB API), **provision** is the operation where the platform asks the service broker to create a new service instance according to a service offering and a service plan published in the catalog. For example, a development team selects the standard PostgreSQL plan for the `orders` application; the platform sends a provision request, and the broker translates that request into creating a database, user, network configuration, and required resources in the backend system.

The `SPRING_CLOUD_SERVICE_BROKER` module uses Spring Cloud Open Service Broker to implement this contract with Spring. The broker needs to understand the request structure, validate the service and plan, manage `instance_id`, handle parameters, decide between synchronous and asynchronous execution, and return a response that the platform can continue using throughout the service instance lifecycle.

The standard endpoint for provisioning is:

```http
PUT /v2/service_instances/{instance_id}
```

This is an idempotent request keyed by the instance identifier. The platform may resend the request when it does not receive a response due to a timeout or network failure. The broker must recognize repeated calls and avoid creating additional resources for the same service instance.

## Four Main Components of the Request

The request consists of the service instance identifier in the path, service/plan selections in the body, and control parameters in the query string or headers.

| Component | Location | Meaning |
|---|---|---|
| `instance_id` | Path | Platform-assigned ID identifying the service instance. |
| `service_id` | JSON body | ID of the service offering published by the broker in the catalog. |
| `plan_id` | JSON body | ID of the selected plan belonging to the service. |
| `accepts_incomplete` | Query string | Indicates whether the platform allows the broker to accept an asynchronous operation. |
| `X-Broker-API-Version` | HTTP header | Version of the OSB API used by the platform. |

Common body fields:

| Field | Required | Purpose |
|---|---|---|
| `service_id` | Yes | Selects the service offering in the catalog. |
| `plan_id` | Yes | Selects a valid plan belonging to that service. |
| `context` | Platform-dependent | Provides platform-sent context, such as platform instance details or integration data. |
| `organization_guid` | Platform-dependent | Identifier of the organization containing the application or service instance. |
| `space_guid` | Platform-dependent | Identifier of the corresponding space or deployment region. |
| `parameters` | Optional | User-provided options, described or constrained by the plan's schema. |

Not every platform sends all optional fields. The broker should properly handle the fields supported by the contract and the platform, without relying on an `organization_guid` or `space_guid` value if the deployment environment does not provide them.

## Provision Request Example

Suppose the broker's catalog publishes a PostgreSQL service with ID `svc-postgresql` and a standard plan with ID `plan-standard`. The platform wants to create an instance with ID `inst-orders-001`:

```http
PUT /v2/service_instances/inst-orders-001 HTTP/1.1
Host: broker.example.internal
Content-Type: application/json
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>
```

```json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-standard",
  "context": {
    "platform": "example-platform",
    "platform_instance_id": "platform-prod-01"
  },
  "organization_guid": "org-100",
  "space_guid": "space-orders",
  "parameters": {
    "database_name": "orders",
    "storage_gb": 20,
    "backup_enabled": true
  }
}
```

The values in the example are for illustration only. The broker must not assume that `database_name`, `storage_gb`, or `backup_enabled` are valid parameters for every plan. It must validate against the schema and rules specific to the selected service/plan.

`instance_id` is in the URL, so it is not repeated in the JSON body. The broker must preserve this ID in its state store so subsequent retrieve, update, bind, unbind, and deprovision requests can reference the exact resource.

## Validation and Checks Before Creating Resources

Provisioning is an operation that can incur costs and grant access to infrastructure. The broker should complete the following checks before calling the backend system:

1. Authenticate that the request comes from an authorized platform and verify the secure connection.
2. Read `instance_id` from the path, checking that the value is non-empty and within the bounds accepted by the application.
3. Verify that the body contains valid `service_id` and `plan_id`.
4. Look up the service in the catalog and verify that the plan belongs to that exact service.
5. Check that the plan is still offered and can be provisioned in the current state.
6. Validate `parameters` against the schema, data types, resource limits, and business policies.
7. Check `context`, `organization_guid`, and `space_guid` according to platform capabilities; do not treat client-supplied data as proof of authorization without verification.
8. Look up `instance_id` to detect duplicate or conflicting requests before creating resources.

For example, if `plan-standard` only allows `storage_gb` between 10 and 100, a request asking for 500 GB must be rejected before issuing a command to create a database or volume. If the plan does not support backups, the broker must reject or handle the parameter according to its published policy, rather than silently creating a resource with a configuration different from the user's intent.

## Response Contract

The response reflects the actual state of the operation. The broker must distinguish between a resource that has finished being created and a request that has only been accepted for later processing.

| HTTP status | Meaning | When to use |
|---|---|---|
| `201 Created` | The service instance was just created successfully. | Provisioning completed synchronously. |
| `200 OK` | The service instance already exists and the request is recognized as a matching duplicate operation. | The platform retries a completed request; the broker returns a consistent result per the contract. |
| `202 Accepted` | The broker has accepted the request, but the operation is still running. | Used only when the platform allows asynchronous processing and the broker can track progress. |
| `400 Bad Request` | Request is malformed or missing required structure. | Invalid JSON or missing required fields. |
| `401 Unauthorized` / `403 Forbidden` | Unauthenticated or not permitted. | Invalid credentials or the caller lacks permission. |
| `409 Conflict` | Request conflicts with the current instance state. | Same `instance_id` but the request is incompatible with the stored service/plan or state. |
| `422 Unprocessable Entity` | Request cannot be processed under current conditions. | Invalid parameters or the broker requires async while the platform disallows it. |
| `5xx` | Error on the broker or a dependent system. | Unexpected error while processing the request. |

Specific error codes must adhere to the OSB API version and the conditions of each endpoint. Error responses should be structured per the contract, providing enough information for the platform to understand the cause without exposing stack traces, credentials, or sensitive data.

Example response on synchronous creation success:

```http
HTTP/1.1 201 Created
Content-Type: application/json
```

```json
{
  "dashboard_url": "https://console.example.internal/services/inst-orders-001"
}
```

`dashboard_url` is an optional field. If the broker has no management UI for the instance, this field can be omitted. When a request is retried and the instance is already provisioned, the broker must respond according to the stored state and avoid creating a second resource.

## Synchronous vs. Asynchronous via `accepts_incomplete`

Some resources can be created quickly, while provisioning a database cluster, configuring networking, creating volumes, or calling cloud APIs can take a long time. The OSB API lets the platform indicate upfront whether it accepts incomplete operations using the `accepts_incomplete` query parameter.

### Synchronous Provisioning

If the broker can finish within the request processing window, it creates the resource and returns a success response only after the result is confirmed. Simple flow:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant H as Infrastructure
    P->>B: PUT /v2/service_instances/{instance_id}
    B->>B: Validate service, plan, parameters
    B->>H: Create resource
    H-->>B: Resource ready
    B->>B: Save SUCCEEDED state
    B-->>P: 201 Created
```

Being able to invoke the resource creation API is not enough to conclude success. The "provisioned" condition must be clearly defined: whether the database exists, the endpoint is reachable, required permissions are configured, or only a creation request was submitted.

### Asynchronous Provisioning

If the operation takes a long time and the platform sends `accepts_incomplete=true`, the broker can accept the work, save state, and return `202 Accepted`. The response may include an `operation` value for the platform to use when polling status:

```http
PUT /v2/service_instances/inst-orders-001?accepts_incomplete=true HTTP/1.1
Content-Type: application/json
```

```json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-standard",
  "parameters": {
    "storage_gb": 20
  }
}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "operation": "provision-op-001"
}
```

`operation` is a broker-managed ID identifying the asynchronous execution. The broker must store it alongside `instance_id`, the operation type, status, and update timestamp. The platform continues polling the `last_operation` endpoint for that instance until it receives a completed or failed state.

If the broker requires asynchronous processing but the request does not allow it (`accepts_incomplete` is not enabled), the broker must return the appropriate error per the OSB API, typically `422 Unprocessable Entity` with error code `AsyncRequired`. The broker must not return `202` and expect the platform to poll when the platform has not accepted this model.

Asynchronous flow:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant Q as Job worker / queue
    participant H as Infrastructure
    P->>B: PUT ...?accepts_incomplete=true
    B->>B: Validate and save instance PROVISIONING
    B->>Q: Persist job durably
    B-->>P: 202 Accepted + operation
    Q->>H: Create database/cluster
    H-->>Q: Result
    Q->>B: Update SUCCEEDED or FAILED
    P->>B: GET .../last_operation?operation=...
    B-->>P: State=success or state=failed
```

The critical point is that the job must be persisted durably before returning `202`. If the broker returns `202` but loses the job on process restart, the platform will poll forever without any actual work running. You can use a transaction combined with an outbox, a durable queue, or a recoverable job orchestration mechanism.

## Managing Service Instance State

Provisioning is not just an API call. The broker must manage state all the way from receiving the request until the resource finishes creating or fails.

A simple state machine:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PROVISIONING
    PROVISIONING --> SUCCEEDED
    PROVISIONING --> FAILED
    FAILED --> PROVISIONING: Controlled retry
    SUCCEEDED --> [*]
```

| State | Meaning | Appropriate action |
|---|---|---|
| `REQUESTED` | The broker has recorded the request. | Validate, normalize data, and schedule processing. |
| `PROVISIONING` | The backend system is creating the resource. | Track the job, timeouts, and retries. |
| `SUCCEEDED` | The resource meets readiness criteria. | Return a success result and allow subsequent operations. |
| `FAILED` | Provisioning failed. | Safely record the error, handle partial resources, and allow retries per policy. |

The states in the table are an illustrative internal model. The `last_operation` response must map these states to the OSB API-defined values, such as `in progress`, `succeeded`, or `failed`; do not return raw internal state names if they do not match the contract.

An instance record might store:

```text
instance_id
service_id
plan_id
parameters_fingerprint
provider_resource_id
provision_state
current_operation_id
created_at
updated_at
failure_code
```

It is not always necessary to store every parameter verbatim if they contain secrets. A fingerprint can be stored to compare duplicate requests, while sensitive information must be encrypted or managed via a secret store.

## Idempotency and Handling Retried Requests

HTTP `PUT` is designed for idempotent semantics: sending the same request multiple times to the same resource must not produce multiple unintended side effects. In the OSB API, `instance_id` is the central identifier for the broker to recognize that a provision request targets the same service instance.

The broker should handle three scenarios:

| Scenario | Expected behavior |
|---|---|
| `instance_id` does not exist yet | Record the request and start provisioning. |
| `instance_id` already exists with the same service, plan, and compatible configuration | Do not create the resource again; return a result or in-progress state consistent with the previous attempt. |
| `instance_id` already exists, but the request has a conflicting service, plan, or configuration | Return an appropriate conflict error; do not silently overwrite instance data. |

One way to implement this is to add a unique constraint on `instance_id`, then handle concurrent inserts by re-reading the existing record. When two requests arrive simultaneously, you cannot simply check `findById` and then insert, because both processes might simultaneously see "does not exist." A database unique constraint, instance-level locking, or optimistic locking helps protect the critical section.

Additionally, consider the case where the backend API created the resource, but the broker lost connectivity before recording `provider_resource_id`. On retry, the broker must reconcile using a provider idempotency key, a resource name derived deterministically from `instance_id`, or a lookup operation for the created resource. Without this mechanism, retries can produce duplicate databases or clusters.

## Implementing the Provision Flow in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides an abstraction for applications to implement service instance creation business logic. Depending on the library version, a service typically implements the `ServiceInstanceService` contract and handles instance creation requests via `CreateServiceInstanceRequest`, returning `CreateServiceInstanceResponse`.

The example below is Java pseudocode illustrating responsibility boundaries; exact builder names and signatures should be verified against your application's dependency version:

```java
@Service
public class PostgresInstanceService implements ServiceInstanceService {

    private final Catalog catalog;
    private final InstanceRepository instances;
    private final ProvisioningCoordinator coordinator;

    @Override
    public Mono<CreateServiceInstanceResponse> createServiceInstance(
            CreateServiceInstanceRequest request) {

        return Mono.defer(() -> {
            ServiceDefinition service = catalog.getServiceDefinition(
                    request.getServiceDefinitionId());
            if (service == null) {
                return Mono.error(new InvalidServiceException());
            }

            PlanDefinition plan = service.getPlan(request.getPlanId());
            if (plan == null) {
                return Mono.error(new InvalidPlanException());
            }

            return instances.findById(request.getServiceInstanceId())
                    .flatMap(existing -> coordinator.handleDuplicate(existing, request))
                    .switchIfEmpty(coordinator.startProvision(request, service, plan));
        });
    }
}
```

This is an illustrative structure, not code that compiles as-is: `InvalidServiceException`, `InvalidPlanException`, the repository, and the coordinator are application components; getters, return types, and how the catalog is retrieved must be confirmed against the framework version. The key idea is that the protocol handler should not bundle all database creation logic, retry management, and state persistence into a single method. Separate provisioning business logic into a service/coordinator so it can be tested and recovered independently.

A common division of responsibilities:

- `CatalogService`: publishes the services and plans supported by the broker.
- `ServiceInstanceService`: receives create, read, update, or delete instance requests per the framework contract.
- `ProvisioningCoordinator`: orchestrates synchronous/asynchronous execution and state transitions.
- `InstanceRepository`: stores state and ID mappings.
- `InfrastructureAdapter`: calls provider APIs or Kubernetes operators to create resources.
- `OperationRepository`: stores operation IDs and polling results.

## Security and Input Handling

`parameters` and `context` come from the platform request, so they must be treated as untrusted input requiring validation. The broker should:

- Accept only fields permitted by the service/plan schema.
- Validate sizes, data types, enum values, capacity limits, and cross-field constraints.
- Verify caller permissions before creating resources or consuming quota.
- Encrypt credentials and secrets at rest; avoid logging them or exposing them in error messages.
- Restrict the permissions of the service account the broker uses to operate on infrastructure.
- Validate user-supplied URLs or endpoint addresses to prevent unintended calls to out-of-scope internal systems.

`organization_guid`, `space_guid`, and `context` can help the broker apply quotas, naming conventions, or isolation policies. However, this data must be cross-checked against the authenticated platform identity. Do not trust a client-sent `organization_guid` if the broker has not verified that the caller is authorized to provision resources for that organization.

## Observability, Timeouts, and Recovery

Provisioning often involves multiple steps in systems external to the broker. Structured logs and correlation IDs are needed to link the HTTP request, instance, operation, and provider calls. These IDs aid traceability, but logs must not contain passwords, tokens, or sensitive payloads.

Useful metrics include provision request count by status, instance creation duration, active job count, retry count, provider error rate, and the number of instances stuck in `PROVISIONING`. Timeouts should be configured for provider calls, along with retry rules based on error type; do not retry infinitely on configuration or authorization errors.

When the broker restarts, the worker needs to find operations still in a running state, check the actual status at the provider, and resume or finalize the operation. When the outcome cannot be determined due to an ambiguous timeout, the broker must perform reconciliation before issuing a create command again.

## Provision Contract Verification Checklist

1. A valid request with `service_id`, `plan_id`, and `instance_id` creates exactly one service instance.
2. A nonexistent service ID or a plan not belonging to the service is rejected before calling the provider.
3. Parameters outside the schema or exceeding plan limits are handled properly.
4. Repeated requests with the same instance and configuration do not create duplicate resources.
5. Repeated requests with the same instance but conflicting data return an appropriate error.
6. Synchronous provisioning returns success only after the resource meets readiness criteria.
7. Asynchronous provisioning returns `202` only when `accepts_incomplete=true` and the operation has been durably persisted.
8. A request that disallows async when async is required returns an `AsyncRequired` error per the contract.
9. `last_operation` returns the correct status for in-progress, succeeded, or failed operations.
10. Provider errors, timeouts, and restarts do not lose track of the instance or create duplicate resources.
11. Responses and logs do not leak credentials or sensitive data.

## Conclusion

`PUT /v2/service_instances/{instance_id}` is the starting point of the service instance lifecycle in the OSB API. A compliant broker must validate the service/plan and parameters, maintain stable instance identifiers, provision safely under retries, choose synchronous or asynchronous execution based on `accepts_incomplete`, and persist enough state for the platform to continue tracking. Spring Cloud Open Service Broker provides the protocol integration layer; resource creation logic, state management, idempotency, and recovery still need to be clearly designed in the broker application.
