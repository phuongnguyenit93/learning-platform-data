# Processing Flow from HTTP Request to Business Service and HTTP Response

## Context and Objectives

In a service broker conforming to the Open Service Broker API (OSB API), a platform such as Cloud Foundry or a Kubernetes integration system calls the broker over HTTP to discover the catalog, provision service instances, change plans, reclaim instances, or create bindings for applications. The broker receives that standardized HTTP contract, translates the request into business actions, orchestrates resource provisioning systems, and returns results according to the OSB API contract.

The processing flow requires a clear boundary among four responsibilities:

1. **HTTP and input protection layer** receives connections, authenticates, routes, validates headers, and decodes requests.
2. **OSB API controller layer** understands endpoints, request/response structures, and HTTP status codes; it translates requests into appropriate service calls.
3. **Business layer** decides what the broker must do, validating instance state, policies, plans, ownership, and operation idempotency.
4. **Infrastructure integration layer** translates business intent into calls to Kubernetes, Cloud Foundry, or other resource provisioning systems.

In Spring Cloud Open Service Broker, the framework provides the HTTP components and service contracts for the broker application to implement. The application focuses on implementing services such as `CatalogService`, `ServiceInstanceService`, and `ServiceInstanceBindingService`, while adding repositories, queues, and infrastructure adapters as needed. This layering keeps HTTP details from leaking into business logic and keeps provider details from altering the OSB API contract.

## Overall Picture

A request travels from the platform through the network and HTTP layer, is mapped to a request object, passes through a business service, optionally calls an infrastructure adapter, and returns as an HTTP response. The example below illustrates a service instance provisioning operation; the synchronous and asynchronous branches have different HTTP termination points.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as CF/Kubernetes Platform
    participant G as Ingress or API Gateway
    participant H as Spring Boot HTTP stack
    participant C as OSB Controller
    participant S as Business Service
    participant DB as Repository
    participant Q as Outbox or queue
    participant W as Worker
    participant A as Infrastructure Adapter
    participant I as Provider API

    P->>G: PUT /v2/service_instances/{instance_id}
    G->>H: Forward request over TLS
    H->>C: Authenticate, route, decode JSON
    C->>S: CreateServiceInstanceRequest
    S->>DB: Read state and check idempotency
    alt Synchronous completion
        S->>A: Create resource
        A->>I: Call provider API
        I-->>A: Resource creation result
        A-->>S: Resource details
        S->>DB: Save ready state
        S-->>C: Provisioning result
        C-->>H: Map body and HTTP status
        H-->>G: HTTP response
        G-->>P: Completion result
    else Accepted for asynchronous processing
        S->>DB: Save instance and pending operation
        S->>Q: Record pending event
        S-->>C: Result with operation ID
        C-->>H: 202 Accepted
        H-->>G: HTTP response
        G-->>P: Broker accepted request
        W->>Q: Receive job
        W->>A: Create resource
        A->>I: Call provider API
        I-->>A: Result
        A-->>W: Processing outcome
        W->>DB: Update operation and instance
        P->>C: GET .../last_operation
        C->>S: Look up operation status
        S->>DB: Read latest state
        DB-->>S: succeeded or failed
        S-->>C: Last operation response
        C-->>P: HTTP response
    end
~~~

The diagram highlights two concepts to distinguish. The HTTP controller is where the communication contract is enforced; the business service is where actions are decided. Additionally, a request may end at `202 Accepted` while provisioning work continues in a worker. In that case, the platform uses the `last_operation` endpoint to query status later.

## 1. Receiving the HTTP Request

The platform sends a request to the broker's URL. The HTTP method, path, query string, headers, and JSON body together define the operation. Several common OSB API endpoints include:

| Operation | Endpoint | Meaning |
|---|---|---|
| Read catalog | `GET /v2/catalog` | Retrieve the list of services and plans published by the broker |
| Provision instance | `PUT /v2/service_instances/{instance_id}` | Request creating a service instance |
| Read instance | `GET /v2/service_instances/{instance_id}` | Retrieve instance details if the broker supports this operation |
| Update instance | `PATCH /v2/service_instances/{instance_id}` | Change plan or allowed parameters |
| Reclaim instance | `DELETE /v2/service_instances/{instance_id}` | Request deleting the provisioned resource |
| Poll operation | `GET /v2/service_instances/{instance_id}/last_operation` | Retrieve asynchronous processing status |
| Create binding | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Create connection details for an application |
| Delete binding | `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Revoke binding details |

### Network Layer and HTTP Server

In real deployment environments, requests typically pass through a load balancer, ingress, or reverse proxy before reaching Spring Boot. These components may terminate TLS, limit body sizes, enforce timeouts, forward headers, and select a broker instance. Proxy configuration must preserve the scheme, host, and path prefix published by the broker; if a proxy adds or strips prefixes incorrectly, the platform may call the wrong endpoint or receive invalid URLs.

The HTTP server accepts the request, creates a processing context, and forwards it to the application's router. At this stage, a request ID or trace context can be attached to correlate logs across the gateway, broker, and worker. The request ID serves single-call observability; it does not replace idempotency mechanisms for provisioning operations.

### Authentication, Version, and Headers

Brokers typically protect endpoints using credentials configured by the platform and broker, commonly HTTP Basic Authentication over TLS. Authentication must occur before executing business logic. Do not write the `Authorization` header, broker passwords, tokens, or sensitive information into logs.

OSB API headers serve distinct roles:

- `X-Broker-API-Version` indicates the API contract version used by the platform. The broker must verify that this version falls within the supported range.
- `X-Broker-API-Originating-Identity`, if sent, carries identity information for the originating user or component from the platform. The broker can use it for auditing or policies, but must decode and validate the data carefully.
- `Content-Type: application/json` describes the body format for requests with payloads. The broker must reject or explicitly handle unsupported formats.
- The query parameter `accepts_incomplete=true` indicates that the platform accepts an operation completing asynchronously on endpoints that support it.

Broker authentication credentials and originating user identity do not mean the same thing. Broker authentication proves the caller is permitted to call the API; originating identity provides context about the user or component behind the caller. When tenant-level authorization is required, the broker must still validate tenant and instance ownership in business logic.

### Routing and Request Decoding

After passing the input protection layer, the router selects a handler based on HTTP method and path. For example, `PUT /v2/service_instances/{instance_id}` is distinguished from `DELETE` on the same path because the two methods represent different intents.

The framework decodes JSON into the corresponding request structure, extracts path variables and query parameters, and checks basic formatting rules. For provisioning requests, the body usually contains `service_id`, `plan_id`, `organization_guid`, `space_guid`, `parameters`, and `context` depending on the platform. `instance_id` taken from the path is the identifier the platform uses to reference the instance in subsequent calls.

Successfully decoding JSON does not mean the request is valid from a business standpoint. A body can be syntactically valid yet specify a non-existent service or plan, omit required parameters, exceed quota, or conflict with the instance's state. Those checks belong to the business service.

## 2. OSB API Controller Translates Requests into Service Calls

The controller is the translation layer between the HTTP protocol and the application's service contract. With Spring Cloud Open Service Broker, the framework handles most of providing OSB endpoints, mapping HTTP data into request objects, and converting service results into protocol-compliant responses.

Controllers typically perform the following tasks:

1. Receive the method, path variables, query parameters, and headers after the ingress stage.
2. Use decoders to construct well-structured request objects.
3. Validate protocol-level conditions such as API version, data format, and required parameters.
4. Call the service corresponding to the use case.
5. Convert results or errors from the service into HTTP status codes, response headers, and JSON bodies per the OSB API.

Controllers should not create Kubernetes namespaces, call cloud provider APIs, compute quotas, or make business state decisions directly. If those decisions sit inside controllers, the same rules easily get duplicated across endpoints and become difficult to unit test.

### Mapping Endpoints to Services

In a Spring Cloud Open Service Broker application, service interfaces represent the groups of capabilities provided by the broker:

| Service group | Primary responsibility | Example operations |
|---|---|---|
| `CatalogService` | Publish the catalog of services and plans | Read catalog |
| `ServiceInstanceService` | Manage the service instance lifecycle | Create, retrieve, update, delete, and check last operation |
| `ServiceInstanceBindingService` | Manage bindings attached to an instance | Create, retrieve, or delete bindings |

Specific method names depend on the library version, but the mapping principle remains constant: catalog endpoints route to the catalog service; instance lifecycle endpoints route to the service instance service; binding endpoints route to the binding service. Request objects hold protocol data, while services decide how to process that data.

Spring Boot auto-configuration can register framework components when the application provides the required beans. Therefore, when implementing a broker, it is important to understand which parts the framework already supplies and which parts the application must implement itself. Do not create a second controller for the same endpoint if the framework already owns that route.

## 3. Business Services Orchestrate Use Cases

The business service receives the request object from the controller and translates it into a domain-meaningful use case. For instance, an instance provisioning request can be translated into a `ProvisionServiceInstance` command containing the instance identifier, service, plan, tenant, parameters, and platform context.

The business service is responsible for decisions such as:

- Whether the service and plan exist, are currently published, and permit provisioning.
- Whether the plan fits the tenant, deployment region, resource limits, and current policies.
- Whether input parameters are valid according to schemas or service-specific rules.
- Whether the instance already exists; whether the current request is a new call or a retry of a previous operation.
- Whether the caller has permission to read, modify, bind, or reclaim the instance belonging to that tenant.
- Whether the operation can complete immediately or must transition to an asynchronous workflow.

The business service does not need to know whether a request arrived via `PUT` or `PATCH` at the HTTP detail level. It needs to know the intended action, normalized data, and required security context. This separation makes it possible to test domain rules without starting an HTTP server.

### Checking State Before Calling Infrastructure

Before creating a resource, the broker typically reads the instance record by identifier and tenant or platform scope. If no record exists, the service validates the service, plan, and parameters, then creates a record in an appropriate state such as `REQUESTED` or `PROVISIONING`. If a record already exists, the service must compare the current intent against the previous operation to handle an idempotent retry or report a conflict.

Do not rely on an in-memory check alone to guarantee uniqueness. Two concurrent requests could both read that the instance does not yet exist. A database unique constraint and controlled insert operation prevent creating two records or two resources for the same identifier. For a broker serving multiple platforms, the business key may need to combine the platform identifier with `instance_id` to prevent collisions across scopes.

### Persisting State and Orchestration

A lifecycle operation often spans multiple steps: validating data, recording intent, calling the provider, saving the resource ID, and updating state. Do not hold a database transaction open across a long network call. Instead, the service records state and necessary metadata in a short transaction, executes the infrastructure call in the appropriate step, and writes the outcome in a separate transaction.

For asynchronous processing, the transactional outbox pattern prevents situations where the database records an operation but the queued event is lost, or where the queue receives an event while the database transaction rolls back. The service writes both the operation record and the outbox event in the same transaction; a separate publisher forwards the event to the queue. Workers process the event and update operation state.

## 4. Infrastructure Adapters Execute Provider Operations

The infrastructure adapter is the boundary between the broker's business model and a provider's proprietary API. The business service may request "create a database on the standard plan for tenant A"; the adapter translates that request into concrete calls to a Kubernetes operator, cloud database API, or internal system.

Adapters typically handle:

- Translating business plans and parameters into provider-understood configuration.
- Selecting the cluster, project, namespace, region, or account appropriate for the tenant.
- Managing technical credentials and calling the provider API through a configured client.
- Applying timeouts, bounded retries, circuit breakers, and rate limits where appropriate.
- Normalizing provider responses into outcomes understood by the domain.
- Classifying transient errors, configuration errors, permission errors, and unrecoverable errors.

Adapters should not decide whether a plan is sellable or whether a tenant has exceeded quota; those are business policies. Likewise, business services should not depend directly on a provider's proprietary JSON structures. Thanks to adapters, the broker can swap backends or support multiple backends without changing the HTTP contract.

When the provider returns success, the adapter forwards information to persist such as the resource ID, endpoint, status, or metadata. When the provider returns an error, the adapter translates it into a categorized domain error. The service decides how to update state, and the controller is responsible for translating the final error into an OSB API response. Do not return raw internal provider error messages verbatim if their contents could expose addresses, credentials, or infrastructure topology.

## 5. Creating the HTTP Response from Business Outcomes

After the service finishes or accepts the work, the result flows back through the controller and HTTP stack. The service should return a clearly typed result, such as provisioning succeeded, asynchronous operation accepted, or failed due to a domain condition. The controller maps that result to the OSB API response contract.

A complete HTTP response includes:

- **Status code** indicating whether the request succeeded, was accepted for further processing, or failed.
- **Headers** describing content and metadata required by the client.
- **Body** conforming to the OSB API schema, typically JSON; some success responses may not require a body per the endpoint contract.

For synchronous provisioning completion, the broker typically returns `201 Created` with a response body per the contract, possibly containing fields such as a dashboard URL if provided by the broker. For an operation accepted for asynchronous processing, the broker returns `202 Accepted` and an operation identifier for the platform to track. `202` only confirms the broker accepted responsibility for processing; it does not assert that the resource is ready.

For catalog read requests, the controller translates the catalog service response into JSON containing the published services and plans. For bindings, the response may contain connection details and credentials for the application. Such data must be protected as secrets: return it only to authorized callers and never log it.

### Asynchronous Operation Tracking Cycle

When the broker returns `202 Accepted`, the platform can call `GET /v2/service_instances/{instance_id}/last_operation`, including the `operation` query parameter if required by the contract or broker. The broker reads the latest state and returns one of the states such as `in progress`, `succeeded`, or `failed`, along with an appropriate description. The platform can continue polling according to its policy until the operation completes.

Operations need a stable identifier, a link to the instance, and minimal persisted history to support retries, auditing, and incident investigation. If a worker reprocesses the same event, it must recognize that the job is already completed or currently being processed to avoid creating the resource a second time.

### Error Normalization

Errors can occur at multiple layers: failed authentication, malformed JSON request, non-existent endpoint, invalid service or plan, instance not belonging to tenant, provider timeout, or internal broker error. The controller and framework must translate them into status codes and error responses conforming to the OSB API contract.

Typically, authentication/authorization failures are reflected by `401` or `403`; non-existent resources by `404`; state conflicts by `409`; invalid data or parameters by the `4xx` family; and unexpected broker or provider errors by the `5xx` family. Specific codes must follow the conditions and rules of each OSB API endpoint rather than using a single generic status for all errors.

OSB API error bodies typically provide `error` and `description` fields. `error` should be stable so the platform or operators can categorize it; `description` explains enough for actionability without leaking stack traces, SQL, tokens, credentials, or sensitive infrastructure details. Internal logs may include provider error codes and trace IDs for investigation, while filtering out secret data.

## 6. Example Service Instance Provisioning Flow

Suppose a platform requests creating a database from the service broker. The request might look like the following illustration:

~~~http
PUT /v2/service_instances/db-instance-42?accepts_incomplete=true HTTP/1.1
Host: broker.example.internal
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.16
Content-Type: application/json

{
  "service_id": "database-service",
  "plan_id": "standard-plan",
  "organization_guid": "org-123",
  "space_guid": "space-456",
  "parameters": {
    "storage_gb": 20,
    "engine": "postgres"
  },
  "context": {
    "platform": "example-platform"
  }
}
~~~

Processing steps might unfold as follows:

1. Ingress accepts the HTTPS connection, enforces request limits, and forwards to the broker.
2. Spring Security or an equivalent protection layer authenticates credentials. The router selects the instance provisioning endpoint.
3. The framework checks the version header, decodes JSON, and builds the request object. `instance_id` comes from the path; `accepts_incomplete` comes from the query.
4. The service instance service validates the service and plan, validates parameters, checks tenant scope, and looks up any instance with the same identifier.
5. If this is a new request, the broker records the instance and operation in a pending state. A provisioning event is passed to a worker.
6. The worker calls the database adapter. The adapter creates the database on the provider, receiving the resource ID and necessary connection details.
7. The worker persists the outcome, transitions the instance to ready, and transitions the operation to succeeded. On failure, the worker persists a failed state with a normalized error code.
8. The platform calls `last_operation` to read status. The controller maps the stored state into a JSON response per the OSB API.

If the broker can complete quickly and chooses synchronous processing, steps 5 through 7 occur before the initial request finishes; the controller returns the corresponding success response. If the broker needs background processing, the initial request ends with `202 Accepted`, and the platform subsequently polls the operation.

The following pseudocode illustrates the responsibilities of the use case. This is business-modeling code, not a method signature from the Spring Cloud Open Service Broker library:

~~~java
ProvisionResult provision(ProvisionCommand command) {
    var existing = instanceRepository.find(
        command.platformId(), command.instanceId());

    if (existing != null) {
        return idempotencyPolicy.resolve(
            existing, command.requestFingerprint());
    }

    var instance = instanceRepository.insertIfAbsent(
        ServiceInstance.requested(command));

    if (!command.acceptsIncomplete()) {
        var resource = infrastructure.provision(command);
        instanceRepository.markReady(instance.id(), resource.id());
        return ProvisionResult.created(instance.id());
    }

    var operation = operationRepository.create(instance.id());
    outboxRepository.append(
        ProvisionRequested.of(instance.id(), operation.id()));

    return ProvisionResult.accepted(instance.id(), operation.id());
}
~~~

In a real implementation, the synchronous branch must handle cases where the provider cannot finish within the allowed request duration. If the broker only supports asynchronous processing but the platform does not accept incomplete operations, the broker must return an error per the OSB API contract instead of silently holding the connection open too long.

## 7. Idempotency and Duplicate Request Handling

The platform may resend requests on timeouts, dropped connections, or failure to receive a response even when the broker has completed part of the work. Therefore, the broker must design lifecycle operations so retries do not create duplicate resources.

For provisioning, `instance_id` is a critical part of the operation identifier. The broker persists provisioning intent and state under that identifier. Upon receiving the request again:

- If the request carries the same intent as the current operation, the broker returns the existing result or operation per the contract.
- If the request conflicts with data already associated with the instance, the broker returns an appropriate conflict error.
- If the prior operation is still running, the broker does not initiate a second independent provision.
- If the provider already created the resource before the broker could save the result, the adapter or worker needs a lookup/reconcile mechanism to locate the existing resource before attempting to create a new one.

A fingerprint can be computed from the service ID, plan ID, tenant, normalized parameters, and meaningful attributes. Raw secret data should not be placed into observable fingerprints; an appropriate hash can be used while protecting input data. Idempotency must be enforced via persistent storage, unique keys, and concurrency handling, not solely by an in-memory cache inside a single application instance.

Idempotency also applies to delete and binding. Deleting an already-deleted binding or reprocessing a completion event must yield a deterministic result. The goal is for each business intent to produce only one resource effect, even under at-least-once message delivery and retries.

## 8. Distinguishing Reactive Processing from OSB Asynchronous Operations

Some APIs in the Spring ecosystem use reactive types such as `Mono` to represent a result emitted after a pipeline completes. Reactive execution avoids blocking threads on I/O while waiting on databases or providers. However, returning `Mono` from a method does not automatically mean the broker has initiated an OSB asynchronous operation.

The two concepts differ in purpose:

| Concept | Meaning | Sign at HTTP/OSB level |
|---|---|---|
| Reactive or non-blocking | How the application executes I/O and composes results | Can still return a completed response within the current request |
| OSB asynchronous operation | Contract indicating lifecycle work continues after the initial response | Returns `202 Accepted`, has an operation, and supports `last_operation` |

A reactive pipeline can complete quickly and return a synchronous response per OSB. Conversely, an asynchronous OSB operation needs persistent state storage, a worker or background orchestration mechanism, and a way for the platform to poll progress after the initial request ends. Broker design must satisfy both the framework's execution model and the OSB lifecycle contract.

## 9. End-to-End Security and Observability

Because requests cross multiple components, security must be enforced at every boundary:

- Require TLS in transit and protect broker credentials in a secret store.
- Authenticate callers at the HTTP layer; enforce instance ownership and tenant checks in the business layer.
- Validate `service_id`, `plan_id`, `instance_id`, binding ID, and all client-supplied parameters; do not trust `context` merely because it comes from the platform.
- Return binding credentials only to authorized callers; encrypt sensitive data at rest and never write it to logs.
- Bound request sizes, timeouts, retry counts, and provider call rates to mitigate resource exhaustion risks.
- Normalize errors before returning them externally, keeping necessary technical details in access-controlled internal logs.

To trace a request from HTTP through to the worker, the broker should propagate trace context or a correlation ID across internal calls and queue events. Structured logs should record fields such as request ID, operation ID, service ID, plan ID, appropriately masked/hashed instance ID, before and after states, processing duration, and error codes. Do not put tokens, passwords, or binding credentials into logs.

Useful metrics include request counts by endpoint and status code, HTTP latency, pending operations count, operation completion time, failure rate by provider, retry counts, and queue depth. Metrics must have controlled labels to avoid excessive cardinality from instance IDs or tenant IDs.

## 10. Testing Each Boundary

A layered design enables testing individual parts as well as verifying the entire contract:

| Scope | What to verify |
|---|---|
| HTTP contract | Method, path, version header, JSON schema, status codes, and error bodies |
| Controller/service mapping | Each endpoint calls the right service; request objects preserve path, query, and body |
| Business service | Invalid plans, quotas, tenants, instance state, retries, and concurrent conflicts |
| Repository | Unique constraints, transactions, state updates, and operation queries |
| Infrastructure adapter | Provider success, timeouts, permission errors, retries, and partial responses |
| Async workflow | Outbox loses no events, workers reprocess safely, polling returns accurate status |
| Security | Missing or invalid credentials, cross-tenant access, secret leakage in responses/logs |

Integration tests should drive requests through the framework's actual HTTP endpoints to verify status codes and JSON responses match the OSB API. Service tests can use mocked repositories and adapters to focus on domain rules. Adapter tests should verify request/response mapping with providers. For asynchronous operations, simulate workers receiving duplicate events and verify resources are not duplicated.

## Conclusion

The flow from HTTP request to HTTP response is a controlled sequence of transformations: the OSB API protocol is received and authenticated, the controller translates data into service calls, the service applies business rules and orchestrates adapters, and the outcome is mapped back to a contract-compliant response. When each layer respects its responsibilities, the broker can easily add new services and plans, swap providers, support Cloud Foundry or Kubernetes, while maintaining idempotency, security, and observability across both synchronous and asynchronous processing.
