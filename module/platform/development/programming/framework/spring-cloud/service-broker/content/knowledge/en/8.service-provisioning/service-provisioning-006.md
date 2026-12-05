# CreateServiceInstanceResponse, dashboard_url, and Supported Metadata

## Context

In the Open Service Broker API (OSB API), the Platform sends a provision request for the broker to create a service instance according to the selected `service_id`, `plan_id`, and parameters. After processing, the broker must return a contract-compliant response so the Platform knows whether the instance was created, the operation is still running in the background, or the request refers to an already existing instance.

In Spring Cloud Open Service Broker, `CreateServiceInstanceResponse` is the result type that the broker application returns from service instance creation handling. The framework uses this result to construct the HTTP response per the OSB API. The fields typically of interest include:

- `dashboard_url`: the URL for users to access the service instance's management UI, if the broker provides a dashboard.
- `async` and `operation`: indicate that the operation was accepted for asynchronous processing and provide the code for the Platform to track the operation.
- `instanceExisted`: indicates a valid duplicate provision case where the instance already existed, when supported by the library version in use.

An important point is that `metadata` in the catalog is not synonymous with arbitrary metadata in a provision response. The OSB API defines metadata for services and plans to describe product offerings. `CreateServiceInstanceResponse` primarily describes the outcome of the provision operation; you should not add custom JSON fields outside the response schema and expect every Platform to understand or store them.

## 1. Role of CreateServiceInstanceResponse

`CreateServiceInstanceResponse` is the result at the boundary between the business service and the HTTP controller/framework. The service handles provisioning, state persistence, and calling the provider. When finished or when deciding to hand off to background processing, the service returns a response object. The framework inspects that object to select the HTTP status and serialize the body per the OSB API.

General flow:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant C as OSB Controller
    participant S as ServiceInstanceService
    participant R as Repository
    participant I as Infrastructure Adapter

    P->>C: PUT /v2/service_instances/{instance_id}
    C->>S: CreateServiceInstanceRequest
    S->>R: Check instance and idempotency
    S->>I: Provision resource
    I-->>S: Resource result
    S->>R: Save instance state
    S-->>C: CreateServiceInstanceResponse
    C-->>P: 201 Created + response body
~~~

The controller should not construct dashboard URLs, decide operation IDs, or call the provider itself. Those values must come from the business service or a dedicated component orchestrated by the service. The controller/framework is responsible for translating the result to HTTP.

## 2. Synchronous Response and dashboard_url

When the broker finishes provisioning within the request processing window, the Platform receives a `201 Created` response. If the broker provides a management interface for the instance, the body may include `dashboard_url`.

Example response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "dashboard_url": "https://console.example.com/services/db-instance-42"
}
~~~

`dashboard_url` is a URL that users can open to view or manage the service instance through the provider's dashboard. This URL can point to an instance details page, a database management page, or the corresponding service console.

A broker is not required to have a dashboard. If the product does not offer such a UI, omit this field from the response. Never return an empty string, a dummy URL, or an unreachable address just to populate the response.

### Dashboard URL Design Requirements

- **Correct instance:** the URL must point to the exact service instance the Platform just provisioned.
- **Reachable:** the hostname, route, and TLS must work from the environment the user operates in.
- **No secrets:** never embed passwords, access tokens, connection strings, or long-lived credentials in query strings or paths.
- **Independent authentication:** the dashboard performs its own login or permission checks. Knowing the URL must not equal permission to administer the instance.
- **Stable:** if the dashboard URL is persisted by the Platform, the URL should continue pointing to the instance for the lifecycle supported by the broker; domain or route changes require a migration plan.
- **Not a replacement for binding:** the dashboard URL is for the user interface, whereas application connection details are returned via service bindings under a separate contract.

Example in Spring Cloud Open Service Broker:

~~~java
return CreateServiceInstanceResponse.builder()
        .dashboardUrl("https://console.example.com/services/" + instanceId)
        .build();
~~~

This example illustrates the builder API; verify the exact signature against the dependency version in use. `instanceId` must be safely encoded when placed into a URL path, and the dashboard must enforce user authorization server-side.

### Dashboard URL vs. Connection Details

Do not use `dashboard_url` to pass a database endpoint, username, or password to an application. Connection details belong in the binding creation response. The dashboard URL serves users or operators; binding credentials serve consuming applications.

| Information | Where returned | Consumer/Component |
|---|---|---|
| Dashboard URL | Provision response (`dashboard_url`) | User or operator |
| Database host, port, database name | Binding response (`credentials` or appropriate binding structure) | Application |
| Username/password or connection token | Binding response, protected as a secret | Application |
| Service/plan display name, icon, description | Catalog metadata | Platform UI and users when selecting a service |

## 3. Asynchronous Response and operation

Some provision operations need to create infrastructure that takes longer than an HTTP timeout, such as creating a database cluster, provisioning a namespace, configuring networking, or waiting for a provider to finish. When the Platform allows incomplete operations via the `accepts_incomplete=true` query parameter, the broker can accept the request, persist the operation, and continue processing in a worker.

In this case, the broker returns `202 Accepted`. The `operation` field is a reference token for the Platform to send subsequent `last_operation` requests. The operation value is typically an opaque string managed by the broker; the Platform should not infer its internal structure.

Example:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "provision-7f31a9"
}
~~~

Processing flow:

1. The broker validates the request, checks the service/plan, tenant, and idempotency.
2. The broker persists the instance in `PROVISIONING` state and creates a durable operation.
3. The broker writes an outbox event or submits the work to a guaranteed orchestration mechanism.
4. The broker returns `202 Accepted` with the operation ID per the response contract.
5. A worker calls the provider, updates state, and persists the result.
6. The Platform calls `GET /v2/service_instances/{instance_id}/last_operation` to read progress.
7. When the operation finishes, the Platform receives `succeeded` or `failed` per the OSB API contract.

Spring example:

~~~java
return CreateServiceInstanceResponse.builder()
        .async(true)
        .operation(operationId)
        .build();
~~~

Do not set `async(true)` merely because the service uses `Mono`, `CompletableFuture`, or a thread pool. Reactive/non-blocking describes how I/O executes; an OSB asynchronous operation describes an HTTP contract where work continues after the initial response. If the work has already finished before returning the response, return the appropriate synchronous result.

### When Is an Operation ID Needed?

An operation ID is useful when the Platform needs to track work that may extend beyond the initial request. This token must be:

- Unique within the scope the broker uses to look up operations.
- Persisted durably alongside `instance_id` and the operation type.
- Free of credentials, tenant secrets, or sensitive internal details.
- Safe to use in `last_operation` requests.
- Linked to the final state and normalized error information.

If the broker processes synchronously, do not fabricate a dummy operation just to return a string in the response. If processing asynchronously, never return `202` without the ability to query status and recover the work.

## 4. Duplicate Provisioning and instanceExisted

The Platform may resend a provision request after a timeout or dropped connection. The broker must distinguish two cases:

1. The instance already exists with the same provision intent; the new request is a valid retry.
2. The instance already exists, but the service, plan, or parameters differ from the new request.

In the first case, the broker must return a response consistent with OSB API idempotency rules. In the second case, the broker returns `409 Conflict` because the same `instance_id` already represents a different configuration.

Some versions of Spring Cloud Open Service Broker support an `instanceExisted` flag on `CreateServiceInstanceResponse` so the framework can represent the case where the instance already existed. Illustrative example:

~~~java
return CreateServiceInstanceResponse.builder()
        .dashboardUrl(existing.dashboardUrl())
        .instanceExisted(true)
        .build();
~~~

Check the API of your actual dependency before using this builder method. The `instanceExisted` flag does not replace data validation. The broker must still compare the fingerprint of the service ID, plan ID, tenant, and normalized parameters to confirm the duplicate request shares the same intent.

A general handling pattern:

~~~java
var existing = repository.findByPlatformAndInstanceId(platformId, instanceId);

if (existing != null) {
    if (!existing.requestFingerprint().equals(requestFingerprint)) {
        throw new ServiceInstanceAlreadyExistsException(instanceId);
    }

    return CreateServiceInstanceResponse.builder()
            .dashboardUrl(existing.dashboardUrl())
            .instanceExisted(true)
            .build();
}
~~~

The snippet above is pseudocode to explain the rule; exact exception, repository, and builder method names depend on the framework version and application structure. Creating a new instance must be protected by a unique constraint or controlled insert so two concurrent requests cannot both create the resource.

## 5. Supported Metadata in the OSB API

The OSB API includes a `metadata` field in the catalog model so the broker can provide descriptive information about services and plans. This metadata helps the Platform display a clearer catalog, such as display names, images, long descriptions, provider names, documentation, and pricing.

Common keys in catalog metadata include:

| Key | Meaning |
|---|---|
| `displayName` | Friendly name for display |
| `imageUrl` | URL of an image representing the service or plan |
| `longDescription` | More detailed description than the short `description` field |
| `providerDisplayName` | Provider display name |
| `documentationUrl` | URL to documentation |
| `supportUrl` | URL to support page |
| `bullets` | List of feature highlights |
| `costs` | Cost information following the schema structure defined by the OSB API |
| `shareable` | Information on service instance shareability per supported model |

Example metadata on a service plan in the catalog:

~~~json
{
  "id": "postgres-standard",
  "name": "standard",
  "description": "Managed PostgreSQL for general workloads",
  "free": false,
  "metadata": {
    "displayName": "PostgreSQL Standard",
    "imageUrl": "https://assets.example.com/catalog/postgres.png",
    "longDescription": "A managed PostgreSQL plan for production applications.",
    "providerDisplayName": "Example Cloud",
    "documentationUrl": "https://docs.example.com/postgres",
    "supportUrl": "https://support.example.com",
    "bullets": [
      "Automated backups",
      "Managed patching",
      "Private network connectivity"
    ]
  }
}
~~~

Metadata can be placed on a service or plan according to the catalog schema. Standard keys help Platform UIs interpret and display offerings consistently. Some Platforms may ignore unknown keys; therefore, extended metadata must not be used as a required channel to pass data for provisioning logic.

### Metadata Is Not an Arbitrary Provision Response

Do not confuse `metadata` in the catalog with the body of `CreateServiceInstanceResponse`:

| Data | Contract location | Purpose |
|---|---|---|
| `metadata.displayName`, `metadata.imageUrl`, `metadata.bullets` | Service/plan in `GET /v2/catalog` | Product description when users select a plan |
| `dashboard_url` | Provision response | Open the instance management dashboard |
| `operation` | Asynchronous response | Track the provisioning job |
| `credentials` | Binding creation response | Supply connection details to the application |
| `parameters` | Provision/update request | Instance-specific configuration |
| `context` | Request from Platform | Platform or tenant context |

The OSB API does not define an arbitrary `metadata` field in the standard provision response for the broker to return every internal attribute of an instance. If you need to store internal metadata such as actual region, provider resource ID, or engine version, store it in the broker's database or on the provider resource's metadata. Only expose data externally through well-defined OSB API fields that fit their intended purpose.

Do not place credentials, tokens, passwords, or connection strings into catalog metadata. The catalog is read by many components and may be cached; secrets must only be returned to authorized callers in the appropriate binding flow.

## 6. Mapping to Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions for applications to implement the service instance lifecycle. In the create flow, the service implementation receives the request model and returns `CreateServiceInstanceResponse` or the corresponding reactive type depending on the application stack.

Simplified synchronous service example:

~~~java
@Service
class DatabaseServiceInstanceService implements ServiceInstanceService {

    private final ProvisioningService provisioningService;

    DatabaseServiceInstanceService(ProvisioningService provisioningService) {
        this.provisioningService = provisioningService;
    }

    @Override
    public CreateServiceInstanceResponse createServiceInstance(
            CreateServiceInstanceRequest request) {

        var result = provisioningService.provision(
                request.getServiceInstanceId(),
                request.getServiceDefinitionId(),
                request.getPlanId(),
                request.getParameters(),
                request.getContext());

        return CreateServiceInstanceResponse.builder()
                .dashboardUrl(result.dashboardUrl())
                .build();
    }
}
~~~

This is an illustrative example; method signatures and request accessors may vary by library version. The goal is to keep calling the provider, saving state, and building the dashboard URL inside the application service, while the OSB implementation converts the result into the framework's response type.

### Responsibility Boundaries

| Component | Responsibility |
|---|---|
| `ServiceInstanceService` implementation | Receives the request model and returns the response model |
| Provisioning application service | Validates plan, parameters, tenant, idempotency, and state |
| Repository | Stores instance, fingerprint, dashboard URL, and operation |
| Infrastructure adapter | Creates resources on the database provider or Kubernetes |
| Catalog service/configuration | Publishes service and plan metadata |
| Spring Cloud Open Service Broker | Maps response model to OSB API HTTP status/body |

Do not create manual controllers that overlap with endpoints managed by the framework. When the framework provides response serialization, return the proper response type instead of constructing raw JSON or setting HTTP status manually in the service.

## 7. Errors and Unsuccessful Responses

If provisioning fails, the broker must not return a `CreateServiceInstanceResponse` pretending it succeeded. Translate business errors into appropriate OSB API errors so the Platform understands and can retry or notify the user.

Common cases:

| Scenario | Commonly used response | Meaning |
|---|---|---|
| Invalid request or missing data | `400 Bad Request` | Platform needs to fix the request |
| Unauthenticated caller | `401 Unauthorized` | Check credentials |
| Unauthorized caller | `403 Forbidden` | Check authorization |
| Service or plan does not exist | `404 Not Found` per endpoint rules | Invalid catalog or ID |
| Instance ID already exists with different config | `409 Conflict` | Cannot create duplicate instance ID |
| Provider temporarily unavailable | `5xx` or appropriate error per contract and retry policy | Retry may be needed |

Do not return `201 Created` if the provider only accepted the command and has not completed synchronous provisioning. If the broker legitimately accepted background processing, use `202 Accepted` and an operation for tracking. If the worker fails later, `last_operation` status must reflect `failed` with a normalized description.

Error descriptions must not expose stack traces, SQL, credentials, secret contents, or internal addresses. Internal logs can retain provider error codes and trace IDs for investigation with appropriate access controls.

## 8. Securing Dashboard and Metadata

Dashboard URLs and catalog metadata are often stored or displayed by the Platform. Therefore, treat them as data that may traverse multiple components:

- Only return a dashboard URL when the broker actually provides a dashboard and the URL is built from a trusted source.
- Do not assemble hosts from unvalidated `Host` headers or arbitrary user input.
- Use a hostname allowlist or trusted base URL configuration to construct links.
- Do not generate URLs containing long-lived bearer tokens or passwords in the query string.
- The dashboard must authenticate and authorize independently; it may require SSO login or a secure short-lived token flow.
- Catalog metadata must contain only public information, never secrets or tenant-specific data.
- Validate image and documentation URLs to avoid publishing untrusted links or inappropriate content.
- Do not log response bodies containing sensitive data by default.

If a dashboard URL includes a one-time token, design it with a short TTL, narrow scope, and revocation mechanism; however, a stable URL to an independently authenticated dashboard is usually safer.

## 9. Testing CreateServiceInstanceResponse

Tests should verify both the framework's response object and the final HTTP response observed by the Platform.

| Test case | What to verify |
|---|---|
| Synchronous provision with dashboard | HTTP `201`; `dashboard_url` matches the instance |
| Broker without a dashboard | Response contains no dummy or empty URL |
| Asynchronous provision | HTTP `202`; operation ID is returned and durably persisted |
| Platform polling operation | `in progress`, `succeeded`, `failed` states match the worker |
| Retry same request | Does not create resource a second time; returns appropriate idempotent result |
| Same ID with different parameters | Returns conflict per contract |
| Catalog metadata | Metadata resides on service/plan and serializes per schema |
| Provision response | No arbitrary out-of-contract metadata fields |
| Dashboard URL | HTTPS, valid host, no credentials |
| Provider failure | Does not return success response and does not mark instance READY |

Use integration tests through the actual Spring Cloud Open Service Broker HTTP endpoint to verify status/body mapping. Unit tests can verify the application service, fingerprinting, and dashboard URL generation. Adapter tests confirm provider resource IDs and statuses are normalized before saving.

## 10. Implementation Checklist

- [ ] `CreateServiceInstanceResponse` represents only the provision result per the OSB API contract.
- [ ] Synchronously completed provisions return the appropriate status/body.
- [ ] Asynchronous provisions return `202` only when the Platform accepts incomplete operations.
- [ ] Operation ID is durably stored and queryable via `last_operation`.
- [ ] `dashboard_url` is present only when the broker genuinely provides a dashboard.
- [ ] Dashboard URL points to the right instance, is stable, uses HTTPS, and contains no secrets.
- [ ] Dashboard authenticates and enforces access control on its own.
- [ ] Provision retries are handled idempotently; differing configurations return a conflict.
- [ ] `instanceExisted` is used only if supported by the framework version and idempotency conditions are verified.
- [ ] Public metadata is placed in service/plan catalog definitions per the OSB API schema.
- [ ] No arbitrary metadata is added to provision responses, and metadata is not used to pass credentials.
- [ ] Integration tests verify actual HTTP responses and error branches.

## Conclusion

`CreateServiceInstanceResponse` is the provision result contract between the service implementation and Spring Cloud Open Service Broker. `dashboard_url` provides a link to the instance management UI when the broker offers a dashboard; `operation` supports tracking asynchronous provisioning; `instanceExisted` can represent duplicate provision cases depending on library version capabilities. Metadata describing services and plans belongs in the catalog, not as an arbitrary property bag inside the provision response. By properly separating data types, verifying idempotency, and securing the dashboard, the broker can return consistent results to Cloud Foundry, Kubernetes, and other OSB API Platforms.
