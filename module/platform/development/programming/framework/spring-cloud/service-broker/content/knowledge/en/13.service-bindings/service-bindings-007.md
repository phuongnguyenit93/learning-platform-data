# CreateServiceInstanceRouteBindingResponse and route_service_url

Some services do not issue a username/password to an application, but instead sit in the HTTP path between clients and the application to perform processing such as authentication, rate limiting, request filtering, caching, or traffic logging. In Cloud Foundry, this type of service is called a **route service**. The platform binds an application route to a service instance; the router forwards requests through the route service before reaching the application.

When a broker supports this binding type, the binding request carries the application address in `bind_resource.route`. If the broker manages traffic routing under a brokered route service model, the response must provide `route_service_url` so the platform knows where to proxy requests. Spring Cloud Open Service Broker represents that response with `CreateServiceInstanceRouteBindingResponse`.

In the `SPRING_CLOUD_SERVICE_BROKER` module, this lesson focuses on the meaning and usage of the response model together with `route_service_url`, the difference between the application route address and the route service address, catalog declaration requirements, and how to construct responses safely with Spring.

## Learning objectives

After this lesson, you will be able to:

- Explain route services and the difference between route binding and application/credentials binding.
- Identify the role of `bind_resource.route` in requests and `route_service_url` in responses.
- Declare `requires: ["route_forwarding"]` and bind capability in the catalog.
- Know when the broker must return `route_service_url` and when it must not.
- Use `CreateServiceInstanceRouteBindingResponse` and its builder in Spring Cloud Open Service Broker.
- Handle synchronous, asynchronous, and duplicate binding requests according to the OSB API contract.
- Validate URLs, protect proxy traffic flows, and test route bindings.

## 1. What problem does a route service solve?

A web application typically receives requests directly from users or from other systems. There are requirements to process requests before the application receives them, for example:

- Authenticating or checking access permissions in an intermediary layer.
- Rate limiting requests by IP, user, or API key.
- Blocking suspicious requests, enforcing security policies, or filtering content.
- Caching responses to reduce load on the application.
- Recording metrics, logs, or tracing information for traffic.

A route service is a service offering that can mediate requests sent to an application. Instead of embedding all of that functionality into every application, the platform routes requests through a route service bound to the application's route.

For example, a retail application has the route `https://orders.example.com`. The operations team creates a `rate-limiter` service instance and binds the application's route to that instance. The router forwards traffic to the route service; the route service checks request limits and then forwards valid requests to the orders application.

```mermaid
flowchart LR
    C[Client] --> R[Platform router]
    R -->|Bound route| S[Route service]
    S -->|Valid request| A[Orders application]
    A --> S
    S --> R
    R --> C
```

A route service typically handles HTTP/HTTPS traffic at the application network layer. It differs from credentials binding: application binding usually returns credentials or an endpoint for the app to connect to a service itself; route binding provides configuration for the platform to route traffic through an intermediary component.

## 2. Distinguishing `bind_resource.route` and `route_service_url`

Both fields are URLs, yet they represent two different targets:

| Field | Where it appears | Meaning |
|---|---|---|
| `bind_resource.route` | Binding request sent from platform to broker | Application route/address to which the user wants to apply the route service. |
| `route_service_url` | Binding response returned by the broker | Route service address to which the platform/router must proxy requests. |

Example:

```json
{
  "bind_resource": {
    "route": "https://orders.example.com"
  }
}
```

This is the application's route. The broker identifies which application will be mediated and can use this information to configure the route service or create per-binding settings.

The response can contain:

```json
{
  "route_service_url": "https://rate-limiter.example.net"
}
```

This is the route service endpoint. The platform uses this URL as the proxy target for traffic bound for the route sent in the request. Do not return `https://orders.example.com` in `route_service_url`, as doing so would make the router proxy requests right back to the application itself instead of passing through the middleware.

`route_service_url` is also not the URL of the service broker API. The platform does not call the broker's provision/bind endpoints for each application request; the router forwards traffic to the provisioned route service.

## 3. Declaring route service capability in the catalog

So that the platform knows a service supports route forwarding, the broker must declare the capability in the catalog.

Example service definition:

```json
{
  "id": "rate-limiter-service",
  "name": "rate-limiter",
  "description": "Request rate-limiting route service",
  "bindable": true,
  "requires": ["route_forwarding"],
  "plans": [
    {
      "id": "standard-plan",
      "name": "standard",
      "description": "Request rate limiting for applications"
    }
  ]
}
```

These two properties have distinct meanings:

- `bindable: true` indicates that service instances of the service/plan can be bound. The platform should not send bind requests for a non-bindable service/plan.
- `requires: ["route_forwarding"]` declares the route forwarding permission required by the service. In Cloud Foundry, if this capability is missing from the catalog, the platform does not allow users to bind a service instance to a route.

If only certain plans support binding, the broker must declare appropriate bindability at the plan level per the OSB API. The catalog must accurately reflect handler and infrastructure capabilities: do not advertise route forwarding if the broker cannot configure or operate the corresponding traffic path.

`route_forwarding` is a catalog capability, not a parameter in the bind request and not a URL value. The platform uses it to determine whether the service can participate in route bindings.

## 4. Route binding request per OSB API

The platform creates a binding using the endpoint:

```http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}
```

`instance_id` identifies the provisioned service instance. `binding_id` is the unique identifier of the binding within the platform's scope and is reused in unbind operations or binding retrieval.

Illustrative request:

```http
PUT /v2/service_instances/instance-123/service_bindings/route-binding-456?accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.17
Content-Type: application/json
Authorization: Basic <credentials>

{
  "service_id": "rate-limiter-service",
  "plan_id": "standard-plan",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-42",
    "space_guid": "space-prod"
  },
  "bind_resource": {
    "route": "https://orders.example.com"
  },
  "parameters": {
    "requests_per_minute": 600
  }
}
```

Fields to note:

- `service_id` and `plan_id` must match the catalog and existing instance.
- `bind_resource.route` contains the application route to be mediated. For route service bindings, the platform must send this routable address.
- `parameters` may contain binding-specific configuration, such as a request quota. The broker must validate against the schema and plan policy.
- `context` describes the platform and related environment. Do not treat GUIDs in `context` as proof of authentication or ownership.
- `accepts_incomplete=true` indicates the platform accepts asynchronous binding processing if the broker takes longer to run.

In the OSB API, `bind_resource` in general may be absent if the platform has no relevant information. However, for a route service binding, the platform must send `bind_resource.route` so the broker knows which route needs configuring. `app_guid` is data for application/credentials bindings and has moved to `bind_resource.app_guid`; do not use it in place of `route`.

## 5. What is `CreateServiceInstanceRouteBindingResponse`?

In Spring Cloud Open Service Broker, `CreateServiceInstanceRouteBindingResponse` is the response model for a binding creation request attached to a route. This class extends `CreateServiceInstanceBindingResponse`, so it shares binding and asynchronous handling fields while adding the route service URL.

Important properties of the response model:

| Property/builder | Role |
|---|---|
| `routeServiceUrl` | URL to which the platform will proxy requests; serialized to the JSON field `route_service_url`. |
| `bindingExisted` | Indicates whether the binding already existed with the same parameters or was just created; affects synchronous HTTP status. |
| `metadata` | Binding management metadata, such as expiration time or renewal time if supported by the broker. |
| `async` | Indicates that the binding operation is being processed asynchronously. |
| `operation` | Operation identifier for the platform to send back when polling binding status. |

This class is a subtype of `CreateServiceInstanceBindingResponse`. In Spring Cloud Open Service Broker, the `ServiceInstanceBindingService` interface accepts `CreateServiceInstanceBindingRequest` and returns `Mono<CreateServiceInstanceBindingResponse>`. Therefore, the handler can return a `CreateServiceInstanceRouteBindingResponse` via the parent response type.

This is the route binding model. If the business logic creates an application binding to return credentials to an application, use the application binding subtype such as `CreateServiceInstanceAppBindingResponse` and provide the appropriate data.

## 6. Building a synchronous response with the builder

Suppose the broker has configured the route service at endpoint `https://rate-limiter.example.net` and successfully created a new binding. The response can be built as follows:

```java
import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceBindingResponse;
import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceRouteBindingResponse;

CreateServiceInstanceBindingResponse response =
        CreateServiceInstanceRouteBindingResponse.builder()
                .routeServiceUrl("https://rate-limiter.example.net")
                .bindingExisted(false)
                .build();
```

`routeServiceUrl(...)` sets the value for `route_service_url` in the JSON response. `bindingExisted(false)` indicates that the broker just created the binding; Spring Cloud Open Service Broker uses this to return `201 Created` in the synchronous case.

If the binding already exists with the same ID and same parameters, the broker must not create resources or configure the route a second time. In that case, return a response describing the existing binding:

```java
CreateServiceInstanceBindingResponse response =
        CreateServiceInstanceRouteBindingResponse.builder()
                .routeServiceUrl("https://rate-limiter.example.net")
                .bindingExisted(true)
                .build();
```

`bindingExisted(true)` indicates that the binding already existed and no new resource was created; the framework uses this to return `200 OK` in the synchronous response. If the same `binding_id` is resent with a different route or parameters, the broker must report a conflict instead of overwriting the existing binding.

Sample synchronous response on the wire:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "route_service_url": "https://rate-limiter.example.net"
}
```

`metadata` can be added when binding lifecycle management requires it. Do not put secret information or unnecessary data into `metadata`.

## 7. When to return `route_service_url` and when not to?

This decision depends on the network architecture used by the route service.

### 7.1. Broker orchestrates proxying under a fully brokered model

In the fully brokered model, the platform router receives requests and forwards traffic to the route service based on the URL returned by the broker. If the service is deployed this way, the broker must return `route_service_url` in the bind creation response so the platform knows where to proxy requests.

```mermaid
sequenceDiagram
    participant Client
    participant Router as Platform router
    participant Broker
    participant Route as Route service
    participant App as Application

    Broker->>Route: Provision/configure route service
    Client->>Router: Request to orders.example.com
    Router->>Route: Proxy via route_service_url
    Route->>Route: Authenticate / rate limit / process
    Route->>Router: Forward valid request
    Router->>App: Route to application route
    App-->>Router: Response
    Router-->>Route: Response
    Route-->>Router: Final response
    Router-->>Client: Response
```

### 7.2. Network proxy configured out-of-band

Some architectures use a proxy or network appliance already sitting in the traffic path. The broker updates that component's configuration via an administrative API or a separate channel. The platform router does not need to alter the route target based on the binding response.

When network configuration for proxying requests is managed out-of-band, the broker must not return `route_service_url`. Returning a URL may cause the platform to insert an extra proxy hop outside the intended architecture, causing loops or misrouting.

| Architecture | How the platform sends traffic through the route service | Handling `route_service_url` |
|---|---|---|
| Fully brokered | Router proxies directly to the route service declared in the response. | Broker must return the URL. |
| Static/out-of-band | Network infrastructure is already configured to handle the route; broker updates config out-of-band. | Broker must not return the URL. |

Cloud Foundry describes the route service URL as optional in general because both models can exist. Whether it is required depends on the specific implementation: if the router uses the URL to proxy, return it; if the proxy is configured out-of-band, do not return it.

## 8. URL requirements and Cloud Foundry-specific notes

`route_service_url` must point to a route service endpoint capable of receiving traffic from the platform router. For Cloud Foundry, Cloud Controller requires this URL to use the `https` scheme; otherwise, the binding is rejected.

The broker should verify before returning the URL:

- The URL is an absolute URI and uses a scheme supported by the platform.
- Hostname and port point to the actual route service endpoint, not the target application's host.
- The endpoint is reachable by the router from the platform's network.
- The TLS certificate is valid according to the environment's trust configuration.
- The URL is not built by directly concatenating `bind_resource.route` or an untrusted user-supplied value.
- If the URL contains a token or sensitive component, restrict read permissions, avoid logging it, and plan for rotation/revocation.

Do not return `localhost`, loopback addresses, or addresses reachable only from inside the broker container if the platform router cannot reach them. In multi-tenant environments, do not let users arbitrarily control the host of `route_service_url`; doing so could cause the router to send traffic to an uncontrolled endpoint.

### 8.1. Headers when the route service forwards requests

In Cloud Foundry, Gorouter adds several headers to requests sent to the route service:

- `X-CF-Forwarded-Url`: the original URL requested by the client.
- `X-CF-Proxy-Signature`: signature/token for Gorouter to verify that the request was forwarded by the route service.
- `X-CF-Proxy-Metadata`: metadata supporting signature verification.

The route service must preserve these headers when forwarding the request back to the exact original URL so Gorouter recognizes that the request has already passed through the route service. If forwarding to a different address, the route service must strip these signature headers per Cloud Foundry guidance. `X-CF-Proxy-Signature` is sensitive information; do not share or log its value.

These headers are an operational responsibility of the route service, not fields that the broker sets in `CreateServiceInstanceRouteBindingResponse`. The broker must provide the right endpoint and ensure the route service is configured according to the platform's protocol.

## 9. Handling duplicate bindings and conflicts

`binding_id` is a platform-supplied identifier. The broker must store the relationship between instance, binding ID, route, parameters, and the issued route service URL.

| Scenario | Appropriate behavior |
|---|---|
| Binding ID does not exist | Create route service configuration and return `201 Created` with `route_service_url`. |
| Binding ID already exists with same route/parameters | Do not create new resources; return existing binding with `200 OK` if handled synchronously. |
| Binding ID exists but route/parameters differ | Return `409 Conflict`; do not overwrite the old binding. |
| Same binding is being created asynchronously | Return `202 Accepted` consistent with the running operation; do not create a second operation. |
| Binding has already been unbound | Apply broker lifecycle and idempotency policy; do not return a revoked URL as if the binding were active. |

When creating a binding, you can store:

- `instance_id` and `binding_id`.
- Application route from `bind_resource.route`.
- Validated parameters.
- Issued route service endpoint.
- Binding state and provider resource ID.
- Creation/update timestamps and information needed for unbind.

It is not necessary to store the raw request body. Store only the data needed to reconstruct the response, handle idempotency, revoke configuration, and audit; strip or encrypt sensitive data.

## 10. Asynchronous binding

If the broker needs time to create route configurations or register endpoints in network infrastructure, the operation can run asynchronously when the request includes `accepts_incomplete=true`.

A `202 Accepted` response only confirms that the operation has been accepted. The body contains `operation` if the broker provides a tracking code; do not return binding details such as `route_service_url` before the binding is complete.

Example builder for an asynchronous operation:

```java
CreateServiceInstanceBindingResponse response =
        CreateServiceInstanceRouteBindingResponse.builder()
                .async(true)
                .operation("route-binding-2026-00042")
                .build();
```

After `202`, the platform polls the `last_operation` endpoint for service bindings. Once the operation succeeds, the platform can retrieve binding details via the fetch endpoint if the broker advertises `bindings_retrievable: true` in the catalog. The broker must retain the binding record and response data long enough for the platform to read it after the operation finishes.

If the broker only supports async but the request lacks `accepts_incomplete=true`, the broker must reject with `422 Unprocessable Entity` and error code `AsyncRequired`. Do not start a background binding that the platform cannot track.

## 11. Integration in Spring Cloud Open Service Broker

Spring applications typically implement `ServiceInstanceBindingService`. The `createServiceInstanceBinding` method accepts `CreateServiceInstanceBindingRequest` and returns `Mono<CreateServiceInstanceBindingResponse>`. When the request is a route binding, the broker returns the `CreateServiceInstanceRouteBindingResponse` subtype.

Skeleton example:

```java
import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceBindingRequest;
import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceBindingResponse;
import org.springframework.cloud.servicebroker.model.binding.CreateServiceInstanceRouteBindingResponse;
import org.springframework.cloud.servicebroker.service.ServiceInstanceBindingService;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class RouteBindingService implements ServiceInstanceBindingService {

    private final RouteBindingManager routeBindingManager;

    public RouteBindingService(RouteBindingManager routeBindingManager) {
        this.routeBindingManager = routeBindingManager;
    }

    @Override
    public Mono<CreateServiceInstanceBindingResponse> createServiceInstanceBinding(
            CreateServiceInstanceBindingRequest request) {

        return routeBindingManager.createOrFind(request)
                .map(result -> (CreateServiceInstanceBindingResponse)
                        CreateServiceInstanceRouteBindingResponse.builder()
                                .routeServiceUrl(result.routeServiceUrl())
                                .bindingExisted(result.bindingExisted())
                                .build());
    }
}
```

`RouteBindingManager` is an application-defined business service. It is responsible for validating the instance, service/plan, ownership, route, and parameters; creating or locating an existing binding; configuring the backing route service; persisting the result; and returning the verified endpoint. The illustrative code uses `Mono` to represent reactive processing, while the response model is built using the Spring Cloud Open Service Broker builder.

### 11.1. Business steps that should be separated

1. **Validate request:** check `instance_id`, `binding_id`, service/plan, `bind_resource.route`, and parameters.
2. **Authorize:** verify that the caller and tenant have permission to bind this instance/route.
3. **Check idempotency:** look up an existing binding ID; compare normalized route and parameters.
4. **Provision route configuration:** register the route at the proxy/router or configure infrastructure per the architecture.
5. **Persist binding:** save endpoint, state, and data needed for unbind.
6. **Build response:** return `CreateServiceInstanceRouteBindingResponse` with the appropriate URL when synchronous.

Do not let controllers or provider adapters infer URLs from untrusted data. Keep validation, routing, and state persistence logic inside an independently testable business service.

### 11.2. Unbind must revoke the corresponding configuration

When the platform calls `DELETE` binding, the broker must remove the route association or created configuration, then mark the binding as revoked. If `route_service_url` is a shared URL across multiple bindings, do not stop the route service just because one binding was deleted. Remove only the corresponding route association and release resources specific to that binding.

If unbind is asynchronous, persist an operation and let the platform poll binding status. Retrying unbind must not break other routes or bindings.

## 12. Security and reliability

A route service sits in the request path, so it can observe or modify traffic. A wrong URL or hijacked endpoint can divert application requests through an unwanted component.

Principles to follow:

- Return only route service endpoints controlled by the broker or a trusted provider.
- Use HTTPS in Cloud Foundry and configure TLS properly in other environments.
- Do not derive the hostname of `route_service_url` directly from `bind_resource.route`.
- Authenticate and authorize bind requests; do not trust context or routes merely because the platform sent them.
- Restrict access to binding details and route endpoints if the URL contains a token.
- Do not log `X-CF-Proxy-Signature`, credentials, or secrets inside URLs.
- Verify reachability and health of the route service before confirming binding success.
- Use timeouts, bounded retries, and reconciliation if proxy configuration times out.
- Use operation ID/correlation ID for tracing, but do not treat them as authentication mechanisms.

With Cloud Foundry, the route service must obey Gorouter's rules for forwarding verification headers. If the route service forwards the request to the original URL while stripping the signature, Gorouter may reject the request. If forwarding to a different address, the signature headers must be removed per platform documentation.

## 13. Testing route bindings

Both the response model and actual routing behavior should be tested. Key scenarios:

| Scenario | Expected result |
|---|---|
| Catalog has `route_forwarding` and service is bindable | Platform allows route binding. |
| Catalog lacks `route_forwarding` | Platform does not treat the service as a route-bindable route service. |
| Request has valid `bind_resource.route` | Broker configures the binding and returns the exact route service endpoint if required by the model. |
| `route_service_url` does not use HTTPS in Cloud Foundry | Binding rejected by Cloud Controller; tests must catch this before deployment. |
| Same binding ID and same route/parameters | Idempotent response, no duplicate configuration created. |
| Same binding ID but different route | `409 Conflict`. |
| Binding requires async but lacks `accepts_incomplete=true` | `422` with `AsyncRequired`. |
| Async binding completes | `last_operation` returns a terminal state; binding details can be fetched per catalog capability. |
| Unbind a route | Removes only that binding's association; shared route service keeps working if other bindings remain. |
| Route service endpoint unhealthy | Do not mark binding successful; persist error and handle retry/reconciliation. |

Beyond unit tests for builders and validators, add integration tests confirming that the actual JSON response contains `route_service_url`, response status matches `bindingExisted`/`async`, and the platform router can connect to the endpoint. In a test Cloud Foundry environment, verify the full request flow passing through the route service and reaching the target application.

## 14. Common misconceptions

- **Putting the application route into `route_service_url`:** causes the platform to proxy to the wrong target; the application route belongs in `bind_resource.route`.
- **Forgetting `requires: ["route_forwarding"]`:** the platform may disallow route binding even if the handler is already written.
- **Returning a URL in every architecture:** when the proxy is configured out-of-band, the broker must not return `route_service_url`.
- **Using HTTP in Cloud Foundry:** Cloud Controller requires HTTPS for route service URLs.
- **Returning a URL before it is ready:** the platform sends traffic to a non-operational endpoint and user requests fail.
- **Treating route binding identically to credentials binding:** the two binding types have different request resources and response models.
- **Returning binding details in a 202 response:** the async response only provides an operation for the platform to track; binding data is provided only once the operation finishes.
- **Not handling duplicate bindings:** can create multiple route associations or return different URLs for the same binding ID.
- **Not revoking the association on unbind:** traffic continues to be routed through the route service even after the binding is deleted.

## 15. Implementation checklist

- [ ] Service is advertised with `bindable: true` at the proper service/plan level.
- [ ] Catalog declares `requires: ["route_forwarding"]`.
- [ ] Handler accepts and validates `bind_resource.route`.
- [ ] `route_service_url` points to the route service endpoint, not the application route.
- [ ] Broker returns the URL only when the network architecture requires the platform to proxy via that URL.
- [ ] No URL is returned if the proxy is configured out-of-band.
- [ ] Cloud Foundry route service URL uses HTTPS and is reachable by the router.
- [ ] Builder uses `CreateServiceInstanceRouteBindingResponse` properly.
- [ ] `bindingExisted` and `async` accurately reflect the outcome so the framework returns the right HTTP status.
- [ ] Async responses carry a stable operation ID and do not expose binding data before completion.
- [ ] Binding ID, route, and parameters are persisted to support idempotency/unbind.
- [ ] Unbind revokes only the association for the corresponding binding.
- [ ] Endpoints, proxy headers, and secrets are protected; logs contain no sensitive tokens.
- [ ] Tests cover JSON responses, status codes, retries, unbinds, and actual proxy flows.

## Conclusion

`CreateServiceInstanceRouteBindingResponse` is the Spring Cloud response model for route-attached bindings. `route_service_url` tells the platform the route service endpoint to proxy traffic for the route sent in `bind_resource.route`. The broker must declare the `route_forwarding` capability, identify the network architecture accurately before deciding whether to return the URL, and ensure the endpoint is secure and reachable. Combining the Spring builder, idempotent handling, operation tracking, and a proper unbind workflow ensures route binding works consistently across Cloud Foundry and platforms supporting route forwarding.

## References

- [Open Service Broker API specification — Binding and Route Services](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md#binding)
- [Spring Cloud Open Service Broker — CreateServiceInstanceRouteBindingResponse](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/model/binding/CreateServiceInstanceRouteBindingResponse.html)
- [Spring Cloud Open Service Broker — CreateServiceInstanceRouteBindingResponseBuilder](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/model/binding/CreateServiceInstanceRouteBindingResponse.CreateServiceInstanceRouteBindingResponseBuilder.html)
- [Spring Cloud Open Service Broker — ServiceInstanceBindingService](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceBindingService.html)
- [Cloud Foundry — Offering route services](https://docs.cloudfoundry.org/services/route-services.html)
