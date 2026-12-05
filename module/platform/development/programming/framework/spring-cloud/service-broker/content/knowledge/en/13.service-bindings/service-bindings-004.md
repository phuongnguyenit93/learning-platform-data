# Service bindings for applications and service bindings for routes

After a service instance is provisioned, the platform can connect that instance to an application or to a route. Both types of association use the Service Binding API of the Open Service Broker API (OSB API), but their goals and exchanged data differ. Application binding provides connection information or credentials for an application to access a resource. Route binding registers an intermediary service into the request flow passing through a route, typically used for authentication, access control, filtering, or traffic transformation.

With Spring Cloud Service Broker, the broker must identify the target being bound, create the appropriate dependent resources, return the right response, and persist the lifecycle of each binding. `bind_resource.app_guid` typically identifies an application; `bind_resource.route` identifies a route. For a route service, the response can provide `route_service_url` so the platform configures the router to forward requests through the intermediary service.

## 1. What is a service binding?

A service instance represents a provisioned resource, such as a PostgreSQL database. A service binding is the link between that service instance and a specific consumer. The consumer can be an application needing credentials to connect to the database or a route needing to pass through a route service.

A service instance can have multiple bindings. For example, database `db-prod-17` can be bound to `orders-api`, `billing-worker`, and a reporting application. Each binding has its own ID, may have its own credentials or principal, and is deleted independently via the Unbind operation.

Distinguishing the concepts:

| Component | Role |
|---|---|
| Service instance | Main provisioned resource, e.g., a database or message broker |
| Application binding | Grants connection info/access permissions to an application |
| Route binding | Connects a route to an intermediary traffic-processing service |
| Binding ID | Identifier of a specific link supplied by the platform |
| `bind_resource` | Describes the consumer resource the platform wants to bind |
| Binding response | Information returned by the broker so the platform can complete the binding |

A binding has its own lifecycle. Deleting an application binding usually revokes that application's user or credentials, without deleting the main database. Deleting a route binding unlinks the route from the route service, without automatically deleting the target application or service instance.

## 2. Binding endpoints and request structure

The OSB API uses the endpoints:

```text
PUT    /v2/service_instances/{instance_id}/service_bindings/{binding_id}
DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}
```

A binding creation request uses `PUT` with a JSON body. Example application binding:

```http
PUT /v2/service_instances/db-prod-17/service_bindings/orders-api-binding HTTP/1.1
Host: broker.example.com
Content-Type: application/json
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>

{
  "service_id": "postgresql-service-v1",
  "plan_id": "postgresql-standard-v1",
  "bind_resource": {
    "app_guid": "app-orders-42"
  },
  "parameters": {
    "database": "orders"
  }
}
```

Key fields:

- `service_id`: service definition selected when provisioning the instance.
- `plan_id`: plan corresponding to the service instance.
- `bind_resource`: information about the consumer the platform wants to bind. For application bindings, `app_guid` typically identifies the application.
- `parameters`: binding-specific options, such as database/schema name or permissions to grant. The broker must validate them per service policy.
- `context`: platform-specific context information if sent by the platform. This is supplementary context and does not replace authentication and authorization.

`bind_resource` is the object used by the OSB API to describe the resource to be bound. For route bindings, the platform can provide a `route` property containing the route URL. Platforms may support different binding types; the broker must verify capabilities and actual data rather than guessing consumer type from the binding ID name.

## 3. Application binding

### 3.1. Purpose and flow

Application binding grants information for an application to access a service instance. For a database, the broker can create a dedicated database user, assign schema permissions, generate credentials, and return connection details. For a message broker, the broker can create a virtual host, topic permissions, or a dedicated user for the application.

Typical flow:

```mermaid
sequenceDiagram
    participant A as Application Platform
    participant B as Service Broker
    participant DB as Binding Store
    participant S as Service Instance

    A->>B: PUT service_bindings + app_guid
    B->>B: Authenticate and check bindable
    B->>DB: Check instance and binding ID
    B->>S: Create user/permission for application
    S-->>B: Credentials and endpoint
    B->>DB: Save binding + secret reference
    B-->>A: 201 Created + credentials
    A->>A: Deliver credentials to application
```

The platform can inject binding information into the application's runtime environment, such as environment variables or a secret/configuration object. The application uses this information to connect to the service instance.

### 3.2. Binding response for applications

The OSB response can contain `credentials` along with additional fields depending on the service type. Example:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "credentials": {
    "hostname": "postgres.internal.example",
    "port": 5432,
    "database": "orders",
    "username": "orders_app_42",
    "password": "<generated-secret>",
    "sslmode": "verify-full"
  }
}
```

Keys inside `credentials` are defined by the broker and service. The OSB API does not require every broker to use `hostname`, `port`, `username`, or `password`. A URI or another structure matching client libraries can be returned. Credentials must have the minimum permission scope needed by the application.

Do not share a single database superuser across all applications. Each binding should be issued its own principal or credentials if the system supports it. When one application is revoked, the broker can delete only that binding's principal without affecting other consumers.

### 3.3. Credential storage and consistency

The broker needs to store enough information to handle retries, unbinds, and auditing. If the provider returns a secret only once, the broker cannot store just a hash if the platform might resend the same binding request and expect to receive the credentials again. Store the secret encrypted using securely managed keys or store a reference to a secret manager; do not store plaintext passwords in ordinary tables.

A binding record may contain:

| Field | Purpose |
|---|---|
| `platform_instance_id` | Platform scope owning the binding |
| `service_instance_id` | Bound service instance |
| `binding_id` | Binding ID sent by the platform |
| `service_id`, `plan_id` | Associated service and plan |
| `app_guid` | Consumer application if it is an application binding |
| `route` | Consumer route if it is a route binding |
| `provider_principal_id` | User/role/resource ID created in the backend service |
| `credential_ref` | Secret manager or credential store reference |
| `state` | `CREATING`, `READY`, `UNBINDING`, `DELETED`... |
| `created_at`, `updated_at` | Creation and update timestamps |

The states above are internal conventions. The OSB API does not require the broker to return these states in the binding response.

## 4. Route binding and route service

### 4.1. What problem does route binding solve?

Route binding is used when a service does not merely provide credentials to an application, but also needs to participate in the request flow sent to a route. A common model is a route service in Cloud Foundry: the router forwards requests to an intermediary service before the request reaches the destination application.

A route service can perform:

- Token verification or authentication before requests reach the application.
- Client-based rate limiting or quota enforcement.
- Request logging, metrics, and auditing.
- Header filtering, injection, or transformation.
- Policy-based request payload inspection.
- Forwarding requests through a protective component or external integration.

Unlike application binding, the consumer of a route binding is a route URL. The broker usually does not create a database user for a route. Instead, the broker creates or provisions a route service endpoint and returns that endpoint to the platform.

### 4.2. Route binding request

Example request:

```http
PUT /v2/service_instances/edge-security-01/service_bindings/orders-route-binding HTTP/1.1
Host: broker.example.com
Content-Type: application/json
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>

{
  "service_id": "http-route-protection-v1",
  "plan_id": "route-standard-v1",
  "bind_resource": {
    "route": "https://orders.apps.example.com"
  },
  "parameters": {
    "policy": "jwt-validation"
  }
}
```

In this example:

- `bind_resource.route` identifies the route the platform wants to associate with the service.
- `service_id` and `plan_id` identify the provisioned route service.
- `parameters` can select a route processing policy, such as an authentication profile or rate limit.

The broker must validate the platform's authority over both the route and the service instance. Never treat a client sending a URL in `bind_resource.route` as proof that the client owns that route. Route ownership or bindability must be confirmed by the platform or verified by the broker through an agreed trust mechanism.

### 4.3. Response with `route_service_url`

When creating a route binding, the broker can return `route_service_url` in the response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "route_service_url": "https://route-proxy.example.net/instances/edge-security-01"
}
```

`route_service_url` is the route service endpoint URL that the platform/router uses to forward requests. It differs from `bind_resource.route`:

- `bind_resource.route` is the target application route the platform wants to protect or process.
- `route_service_url` is the intermediary service address returned by the broker.

Example traffic flow:

```mermaid
flowchart LR
    C[Client] --> R[Platform Router]
    R -->|route service binding| S[Route Service URL]
    S -->|authenticated / filtered request| A[Application Route]
```

The platform/router configures routing based on the response and the route-service mechanism supported by the platform. The broker should not assume every platform has a route-service-compatible router. With Kubernetes, route binding usually requires specific integration with an Ingress Controller, Gateway API, service mesh, or dedicated gateway; OSB application binding is more common and can be mapped to a Kubernetes Secret or equivalent credential mechanism.

### 4.4. Securing the route service URL

A route service URL may contain authentication info or tokens in certain designs. If so, treat the URL as sensitive data: do not log it in full, do not expose it through metrics, and provide it only to authorized platforms. Prefer TLS and dedicated credentials for authentication, restrict the endpoint to accept traffic only from trusted routers, and verify signatures or authentication mechanisms supported by the platform.

## 5. Comparing application binding and route binding

| Criterion | Application binding | Route binding |
|---|---|---|
| Consumer | An application or workload | A route URL |
| Common field in `bind_resource` | `app_guid` | `route` |
| Purpose | Grant credentials/endpoint for an app to access a service | Insert an intermediary service into a route's request flow |
| Common response | `credentials` | `route_service_url` |
| Example | Dedicated DB user for `orders-api` | JWT validation before requests reach `orders.apps.example.com` |
| Where info is used | Application environment or secret/configuration | Platform router, gateway, or route integration |
| Unbind | Revoke application's principal/credentials | Unlink route and revoke route service configuration |
| Platform dependency | Credential injection mechanism for workloads | Router/gateway must support route services |

A service may support only application binding, only route binding, or both if the broker and platform have the corresponding capabilities. The `bindable` field on service definitions and plans indicates whether the service/plan supports binding; it does not by itself describe every consumer type a platform might use. The broker must advertise appropriate capabilities and validate `bind_resource` on every request.

## 6. Binding lifecycle and the Unbind operation

Creating a binding normally starts with `PUT`. When the platform no longer needs the link, it calls `DELETE`:

```http
DELETE /v2/service_instances/db-prod-17/service_bindings/orders-api-binding?service_id=postgresql-service-v1&plan_id=postgresql-standard-v1 HTTP/1.1
X-Broker-API-Version: 2.17
```

The broker looks up the binding scoped by platform, service instance, and binding ID. For application bindings, the broker revokes the binding's dedicated principal or credentials. For route bindings, the broker removes the route association configuration and revokes any endpoint/token created specifically for that binding.

Unbind must be idempotent. If the binding has already been deleted, duplicate requests must be handled according to the OSB API contract and broker policy without accidentally deleting other resources. The broker must not delete the primary service instance when merely unbinding one consumer.

If the provider needs time to revoke credentials or detach a route, the broker can process asynchronously when the platform sends `accepts_incomplete=true`. In that case, the broker persists an operation, returns `202 Accepted`, and the platform polls `last_operation`. If the provider deletes the binding quickly, the broker can return a synchronous response. Do not return `202` before the binding deletion intent and operation are durably persisted.

## 7. Idempotency and handling duplicate binding requests

The platform may resend `PUT` if a response is lost. If the broker already created a database user before returning the response, a duplicate request may arrive while the binding already exists. The broker should use a unique key on `(platform_instance_id, service_instance_id, binding_id)` and verify the request content.

Scenarios to distinguish:

- **Same binding ID, same consumer, and same parameters:** return the stored binding result per OSB API rules, without creating unintended new principals or credentials.
- **Same binding ID, but different consumer or parameters:** reject the conflict or handle according to explicit policy; do not silently overwrite the old binding.
- **Different binding ID:** can create a separate principal/credential for the new consumer.
- **Worker stopped after the provider created the principal:** on retry, look up the principal by binding key or provider resource ID before recreating it.

Request identity aids log correlation, not as a replacement for an idempotency key. Store request identity if available for traceability, but binding identity and business state determine whether a resource is recreated.

## 8. Implementation in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions for creating and deleting service instance bindings. Applications typically implement `ServiceInstanceBindingService` to handle bind and unbind requests. The request model supplies service instance, binding ID, service/plan, and `bind_resource` details; the response model allows returning credentials or the corresponding binding URLs/fields.

Illustrative application binding example:

```java
@Service
public class DatabaseBindingService implements ServiceInstanceBindingService {

    private final DatabaseCredentialManager credentialManager;

    public DatabaseBindingService(DatabaseCredentialManager credentialManager) {
        this.credentialManager = credentialManager;
    }

    @Override
    public CreateServiceInstanceBindingResponse createServiceInstanceBinding(
            CreateServiceInstanceBindingRequest request) {

        String appGuid = request.getBindResource() == null
                ? null
                : request.getBindResource().getAppGuid();

        if (appGuid == null || appGuid.isBlank()) {
            throw new InvalidBindingRequestException(
                    "Application binding requires bind_resource.app_guid");
        }

        Map<String, Object> credentials = credentialManager
                .createOrLoadCredentials(request.getServiceInstanceId(),
                        request.getBindingId(), appGuid);

        return CreateServiceInstanceBindingResponse.builder()
                .credentials(credentials)
                .build();
    }

    @Override
    public DeleteServiceInstanceBindingResponse deleteServiceInstanceBinding(
            DeleteServiceInstanceBindingRequest request) {

        credentialManager.revokeIfPresent(
                request.getServiceInstanceId(), request.getBindingId());

        return DeleteServiceInstanceBindingResponse.builder().build();
    }
}
```

This is an illustrative example following the library's service interface and builder API; method signatures, packages, and bind resource accessors must be verified against the Spring Cloud Open Service Broker version in use. The key point is that the binding service receives the request, validates the consumer, creates or retrieves credentials by binding ID, and returns an OSB model response.

### 8.1. Handling route binding

For route binding, the service checks `bind_resource.route`, verifies that the route belongs to an authorized platform/tenant, and registers the route with the route-service provider. It then returns the intermediary endpoint URL via the `routeServiceUrl` field if supported by the response model and platform:

```java
String route = request.getBindResource().getRoute();
RouteBindingResult result = routeServiceProvider.bind(
        request.getServiceInstanceId(), request.getBindingId(), route);

return CreateServiceInstanceBindingResponse.builder()
        .routeServiceUrl(result.routeServiceUrl())
        .build();
```

This snippet is illustrative and does not replace route permission checks, endpoint validation, and provider error handling. Never accept an arbitrary URL and immediately send outbound requests to it for verification, as that introduces SSRF risks. Use confirmation data from the platform or a trusted allowlist/registry.

### 8.2. Persisting bindings and secrets

Separate binding metadata from secrets. The binding table stores IDs, consumer type, app GUID or route, provider principal ID, state, and secret reference. The secret manager stores encrypted credentials with restricted access. When returning a response, include only the credentials needed by the platform; do not log the response body.

Whether the broker uses Spring MVC or WebFlux, choose the synchronous or reactive extension point matching the framework version. If creating credentials/routes takes substantial time and the framework/platform supports async binding, persist the operation durably, pass the binding context to a worker, and map status via `last_operation`.

## 9. Compatibility between Cloud Foundry and Kubernetes

Application binding usually maps cleanly across platforms: Cloud Foundry can inject credentials into application environment metadata; Kubernetes can receive credentials via Secrets, External Secrets, or equivalent integration mechanisms. The broker must still adhere to how the platform manages binding IDs and secret lifecycles.

Route binding depends more deeply on the network data plane:

- Cloud Foundry has native router and route-service integration per platform mechanisms.
- Kubernetes typically needs an Ingress Controller, Gateway API, service mesh, or gateway capable of invoking an intermediary service.
- Not every Kubernetes distribution or ingress controller implements the same route service protocol.

Therefore, do not assume a `route_service_url` response will automatically configure a route binding on every Kubernetes cluster. The broker can restrict route binding to registered platform capabilities and advertise the capability only when the target integration truly supports it.

## 10. Security for application and route bindings

Binding is where credentials and access permissions originate, so apply the principle of least privilege:

- Each application binding should have its own principal or credentials if the provider supports it.
- Grant permissions only on the required database/schema/topic; avoid returning system-wide admin credentials.
- Verify the service instance belongs to the correct platform before creating or deleting a binding.
- Verify `app_guid` or route belongs to an authorized consumer/tenant; do not trust an ID or URL merely because it appears in the request body.
- Protect credentials and route service URLs with TLS, a secret manager, and least-privilege access.
- Do not write passwords, tokens, URIs containing secrets, or full binding responses to logs.
- On unbind, revoke only that binding's principal or route registration; do not affect other bindings.
- Keep audit records of binding ID, consumer type, initiator if originating identity is present, and creation/deletion outcomes.

For route bindings, restrict which traffic sources are allowed to call the route service URL. If the endpoint is publicly reachable, it must authenticate the router or apply appropriate protection mechanisms. Checking route domain and tenant ownership prior to registration also prevents one platform from mistakenly binding another tenant's route.

## 11. Testing application binding and route binding

Integration tests should cover:

1. Valid application binding with `app_guid` returns `201` with required credentials.
2. Application binding missing `app_guid` is rejected per broker policy.
3. Created credentials have least privilege and are tied only to the corresponding binding.
4. Retrying with the same binding ID does not create unintended extra users or credentials.
5. Same binding ID with a different app GUID is detected as a conflict.
6. Valid route binding with `bind_resource.route` returns the correct `route_service_url` for the provider/instance.
7. A route outside the permitted tenant or platform is rejected.
8. Platforms without route service support cannot be configured with route bindings beyond actual capabilities.
9. Unbinding an application binding revokes the exact credentials without affecting other bindings.
10. Unbinding a route binding removes the route registration without deleting the primary service instance.
11. Retrying unbind after the provider already deleted the principal/route registration still completes safely.
12. Provider timeout after credential creation; subsequent retry looks up the binding before recreating.
13. Async binding persists the operation before `202`, and `last_operation` accurately reflects status.
14. Secrets do not appear in logs, exceptions, or error responses.

## 12. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing `app_guid` with `route` | Creates binding for the wrong consumer type | Determine consumer from `bind_resource` and platform capabilities |
| Treating `bind_resource.route` as the route service URL | Router points to the wrong destination | Use request route as target route, `route_service_url` as intermediary endpoint |
| Returning `credentials` for route binding unnecessarily | Data leakage and wrong semantics | Return the response fields appropriate for the binding type |
| Sharing one credential across all apps | Hard to revoke individually and expands blast radius | Create dedicated principal/credentials per binding |
| Storing only a credential hash | Cannot return credentials on retry if non-reproducible | Store encrypted secrets or secret manager references per policy |
| Trusting client-submitted route URLs | May bind unauthorized routes or cause SSRF | Verify route ownership, allowlists, and never fetch arbitrary URLs |
| Unbind deletes the entire service instance | Other consumers lose resources | Revoke only resources belonging to the binding ID |
| Assuming all platforms support route services | Binding fails on some clusters | Verify capabilities and specific router/gateway integration |

## 13. Conclusion

Application binding and route binding both link a service instance to a consumer, yet serve two distinct usage flows. Application binding typically uses `bind_resource.app_guid` to issue credentials or an endpoint for an application. Route binding uses `bind_resource.route` to identify the target route and can return `route_service_url` for the platform/router to route traffic through an intermediary service. When implementing with Spring Cloud Service Broker, check `bindable`, validate the consumer, store bindings keyed by platform-scoped IDs, protect secrets, handle retries idempotently, and implement Unbind independently. Route binding requires confirming that the platform/router truly supports route-service integration; application binding can be mapped to Cloud Foundry or Kubernetes credential mechanisms.
