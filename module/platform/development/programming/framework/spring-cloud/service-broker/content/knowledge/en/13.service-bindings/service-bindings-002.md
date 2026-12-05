# PUT service binding and CreateServiceInstanceBindingRequest

In the Open Service Broker API (OSB API), the **bind** operation creates a link between a provisioned service instance and a consumer, typically an application. The platform sends `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` to ask the broker to grant access to that consumer. The broker verifies the instance, service, plan, and consumer identity, then creates credentials or connection information specific to the binding and returns it to the platform.

With the `SPRING_CLOUD_SERVICE_BROKER` module, binding is the step that puts an allocated resource into use. For example, after creating a PostgreSQL instance, the broker can create a separate database user for each application; after creating a Redis instance, the broker can issue a credential with restricted access permissions. Spring Cloud Open Service Broker converts the OSB request into `CreateServiceInstanceBindingRequest`, allowing the business layer to handle validation and binding creation without manually parsing HTTP requests.

## 1. What is a binding and why is a binding ID needed?

A service instance represents a provisioned underlying resource, such as a database, queue, or bucket. A binding represents the association between that instance and a specific consumer. One instance can have multiple bindings:

- Application A receives its own database user and password.
- Application B receives a different user on the same database.
- When Application A stops using the service, the broker can revoke A's credentials without affecting B.

The platform-provided `binding_id` is the unique identifier of a binding within the broker's scope. The broker needs to store this ID along with the instance ID, service ID, plan ID, and consumer identity. The binding ID is reused during unbind, so it must remain stable throughout the association's lifecycle.

Do not use `app_guid` as the binding ID. One application can have multiple bindings to different instances, or multiple distinct bindings to the same instance. Each association requires its own identifier.

## 2. The PUT service binding endpoint

The OSB API endpoint has the following form:

```http
PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id} HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Authorization: Basic <broker-credentials>
Content-Type: application/json

{
  "service_id": "postgres-service-id",
  "plan_id": "postgres-standard-plan",
  "app_guid": "app-456",
  "bind_resource": {
    "app_guid": "app-456"
  },
  "parameters": {
    "database_role": "application"
  },
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-123",
    "space_guid": "space-456"
  }
}
```

Key components:

| Component | Meaning |
|---|---|
| `instance_id` in path | Previously provisioned service instance. |
| `binding_id` in path | Identifier of the binding the platform wants to create. |
| `service_id` | Service ID in the catalog to which the instance belongs. |
| `plan_id` | Plan ID associated with the instance and bind request. |
| `app_guid` | Legacy application identifier; this field is marked deprecated in the OSB API, so prefer `bind_resource` when the platform supports it. |
| `bind_resource` | Information about the consumer or resource that will use the binding, such as an app or route. |
| `parameters` | Additional parameters specific to the bind operation, if the service supports them. |
| `context` | Platform-provided context, such as organization/space information in Cloud Foundry. |

Not every platform sends all fields. The broker must handle optional fields properly according to the OSB API version and target platform. Do not infer that the consumer is an application merely because the request contains `app_guid`; `bind_resource` may describe another type of consumer depending on capabilities and integration.

## 3. bind_resource and app_guid

`bind_resource` describes the resource that will consume the binding. For an application binding, this object typically contains `app_guid`. For other binding types, it may contain route information or related resource details per the OSB API contract.

Example application binding:

```json
{
  "bind_resource": {
    "app_guid": "app-456"
  }
}
```

Example route binding:

```json
{
  "bind_resource": {
    "route": "https://orders.example.com"
  }
}
```

The top-level `app_guid` field in the request is a legacy/deprecated field. The broker may need to support it for compatibility with older platforms, but should normalize consumer data into a unified internal model. If both `app_guid` and `bind_resource.app_guid` are sent and do not match, the broker must apply an explicit compatibility rule or reject the request; never silently pick an arbitrary value.

Do not trust `bind_resource` as independent proof of authentication. The broker authenticates the platform at the HTTP boundary, then checks the consumer ID and context against tenant policies, access permissions, and the stored service instance.

## 4. Conditions for creating a binding

Before creating credentials, the broker needs to verify:

1. The request comes from an authenticated platform and the OSB API version is supported.
2. `instance_id` exists in the broker's state store.
3. `service_id` and `plan_id` match the provisioned instance.
4. The service is advertised as `bindable: true` in the catalog.
5. The instance is in a bindable state, typically `AVAILABLE`.
6. The instance is not `DEPROVISIONING`, `DEPROVISIONED`, or in an error state that disallows issuing new permissions.
7. `binding_id` has not already been used for a different consumer or request.
8. The consumer is permitted to use the instance according to the tenant context and provider policy.
9. Bind parameters are valid according to the schema and plan permissions.

If the service does not support binding, the broker must not create credentials simply because the platform called the endpoint. The `bindable` capability in the catalog must accurately reflect actual capabilities.

## 5. CreateServiceInstanceBindingRequest in Spring Cloud

Spring Cloud Open Service Broker converts the HTTP request into a `CreateServiceInstanceBindingRequest` object and invokes the corresponding service implementation. In versions of Spring Cloud Open Service Broker using the reactive API, the extension point is typically `ServiceInstanceBindingService` with the method `createServiceInstanceBinding(...)` returning `Mono<CreateServiceInstanceBindingResponse>`.

The request model provides the information needed for the business layer to create a binding, typically including:

- Service instance ID and binding ID.
- Service definition ID and plan ID.
- Consumer information such as app GUID or bind resource.
- Binding parameters sent by the platform.
- Platform context.

Illustrative implementation structure example:

```java
@Service
public class BrokerServiceInstanceBindingService
        implements ServiceInstanceBindingService {

    private final ServiceInstanceRepository instanceRepository;
    private final ServiceBindingService bindingService;

    public BrokerServiceInstanceBindingService(
            ServiceInstanceRepository instanceRepository,
            ServiceBindingService bindingService
    ) {
        this.instanceRepository = instanceRepository;
        this.bindingService = bindingService;
    }

    @Override
    public Mono<CreateServiceInstanceBindingResponse> createServiceInstanceBinding(
            CreateServiceInstanceBindingRequest request
    ) {
        return instanceRepository.findById(request.getServiceInstanceId())
                .switchIfEmpty(Mono.error(new ServiceInstanceNotFoundException()))
                .flatMap(instance -> {
                    validateBindingRequest(instance, request);
                    return bindingService.create(instance, request);
                });
    }
}
```

This is an example of how to organize the service layer; repositories, exceptions, and domain services are application-defined components. Getter names, packages, bind resource data types, and interface signatures must match the version of Spring Cloud Open Service Broker that the project uses. Do not copy a signature from another version without verifying your dependencies.

### Role of the request object

The business layer does not need to manually read path variables or parse JSON from `ServerHttpRequest`. The framework already maps the OSB API fields into the request object. This helps:

- Decouple the HTTP protocol from credential creation logic.
- Simplify testing by constructing request objects directly.
- Reuse the same business logic across multiple OSB API-compatible platforms.
- Keep error and response mapping inside the Spring Cloud Open Service Broker integration layer.

However, the request object is still external input data. The broker must still validate all IDs, context, and parameters before executing side effects.

## 6. Binding creation flow

A typical processing flow consists of the following steps:

1. The framework receives `PUT service_bindings` and creates a `CreateServiceInstanceBindingRequest`.
2. The broker looks up the service instance by `instance_id`.
3. Verify service ID, plan ID, instance state, and bindable capability.
4. Normalize the consumer identity from bind resource and context.
5. Check whether the binding ID already exists to handle retries/idempotency.
6. Call the provider to create a dedicated user, role, token, or access permission for the binding.
7. Persist the binding record and secret reference or encrypted credentials per policy.
8. Create a `CreateServiceInstanceBindingResponse` containing credentials and appropriate binding response fields.
9. The framework returns the OSB API response to the platform.

Sequence diagram:

```mermaid
sequenceDiagram
    autonumber
    participant Platform
    participant Broker as Spring Cloud OSB
    participant Service as Binding Service
    participant DB as Binding Repository
    participant Provider

    Platform->>Broker: PUT service_bindings/{binding_id}
    Broker->>Broker: Authenticate + map request
    Broker->>Service: CreateServiceInstanceBindingRequest
    Service->>DB: Find service instance
    DB-->>Service: Instance + plan + state
    Service->>Service: Validate consumer and bindability
    Service->>DB: Check binding ID / idempotency
    Service->>Provider: Create scoped credential
    Provider-->>Service: Credential material
    Service->>DB: Save binding + secret reference
    Service-->>Broker: CreateServiceInstanceBindingResponse
    Broker-->>Platform: 201 Created + credentials
```

## 7. Creating dedicated credentials per binding

The broker should generally not return the service instance's administrative credentials to every consumer. Instead, each binding is issued a dedicated credential with least privilege.

For example, with PostgreSQL:

- The instance has a database `orders`.
- Binding `binding-app-a` creates user `orders_app_a` with only the permissions needed on the database.
- Binding `binding-app-b` creates user `orders_app_b` with separate permissions.
- When unbinding `binding-app-a`, the broker revokes user A without affecting user B or the database.

For example, with Redis, the broker can create a dedicated ACL user for the binding and restrict commands/key patterns. With object storage, the broker can issue an access key scoped to a specific bucket or prefix.

Credentials should include only the information the application needs to connect, for example:

```json
{
  "credentials": {
    "uri": "postgresql://db.example.internal:5432/orders",
    "hostname": "db.example.internal",
    "port": 5432,
    "database": "orders",
    "username": "orders_app_a",
    "password": "<generated-secret>",
    "sslmode": "require"
  }
}
```

This is an example credentials response. Specific field names and formats are designed by the broker and must match how the platform delivers service bindings to applications. Do not return admin passwords or provider tokens if the application does not need them.

## 8. CreateServiceInstanceBindingResponse

When synchronous binding creation succeeds, the broker returns a response model that the framework maps to HTTP `201 Created`. The most important component is usually `credentials`, an object containing connection or authentication details for the consumer.

The OSB API also defines several specialized response fields depending on the binding type:

| Field | Purpose |
|---|---|
| `credentials` | Authentication or connection information for the application to use the service. |
| `syslog_drain_url` | URL for the platform to configure log forwarding to the service. |
| `route_service_url` | Endpoint URL of a route service. |
| `volume_mounts` | Mount descriptions required for volume service bindings. |

Return only the fields appropriate for the service type and advertised capabilities. Do not return all fields simultaneously if the broker does not implement the corresponding functionality.

Example JSON response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "credentials": {
    "uri": "postgresql://db.example.internal:5432/orders",
    "username": "orders_app_a",
    "password": "<generated-secret>"
  }
}
```

Example builder in the business layer (actual builder API must match the library version):

```java
return CreateServiceInstanceBindingResponse.builder()
        .credentials(Map.of(
                "uri", credentials.uri(),
                "username", credentials.username(),
                "password", credentials.password()
        ))
        .build();
```

The response is delivered by the platform to the consumer through the platform's service binding mechanism. The broker must ensure credentials are not logged by controllers, HTTP filters, tracing agents, or exception handlers.

## 9. Binding parameters and bind resource are not the same

These two parts are often confused:

| Field | Question answered | Example |
|---|---|---|
| `bind_resource` | Who or what resource will use the service? | `app_guid`, route, or relevant consumer information. |
| `parameters` | How does the consumer want the binding configured? | Role name, read/write permissions, schema, or connection options. |

Example:

```json
{
  "bind_resource": {
    "app_guid": "app-456"
  },
  "parameters": {
    "access_mode": "read-only",
    "schema": "reporting"
  }
}
```

The broker can create a database user with read-only access to the `reporting` schema. `app_guid` identifies the consumer; `access_mode` and `schema` are business parameters. The broker must validate them and never pass them directly into SQL or provider commands without proper validation and escaping.

If binding parameters contain secrets, apply the same classification, redaction, and secret storage rules as provision parameters. Do not store the raw request or print `request.toString()` to logs.

## 10. Idempotency when the platform retries PUT

The platform may retry requests on timeout or connection loss, even when the broker has already created credentials but the response did not reach the platform. Therefore, the same `binding_id` must not create unexpected extra users/tokens.

The broker should:

- Use `binding_id` as a unique key in the state store.
- Persist the binding's association with `instance_id`, `service_id`, `plan_id`, and consumer identity.
- If the same binding ID is resent with the same semantics, return the previously created result according to security policy.
- If the same binding ID is associated with a different instance or consumer, return a conflict error; do not overwrite the existing binding.
- Use an idempotency key or stable external identity when calling the provider if the provider supports it.
- If the provider created credentials but the broker failed to save the result, provide a lookup mechanism by binding ID to recover.
- Do not generate a new password on each retry if the binding already exists.

The challenge is that credentials are often returned only once. If the broker cannot retrieve credentials again from the provider, it needs to store encrypted secrets or use a secret manager with a retrievable reference. Do not store plaintext passwords in the binding table or logs merely to support retries.

To prevent two concurrent requests from creating the same binding, enforce a unique constraint on `binding_id` and use a claim/lock or compare-and-set mechanism. Do not keep a database transaction open while calling the provider over the network; persist the `CREATING` state, perform the side effect with an idempotency key, then update to `ACTIVE` and save response data once the result is obtained.

## 11. Binding states and coordination with unbind

A simple internal model:

```text
CREATING -> ACTIVE -> DELETING -> DELETED
    |          |          |
    v          v          v
  FAILED     FAILED     RETRY
```

States help the broker handle duplicate requests, provider timeouts, and worker restarts. Before creating a binding, the instance must allow binding. When the instance transitions to `DEPROVISIONING`, the broker stops accepting new bindings. On unbind, the broker revokes only the credentials belonging to that binding and updates the binding state.

Do not delete the entire instance or database when unbinding a single binding. Conversely, deprovisioning an instance must ensure existing bindings are revoked or handled according to a clear policy. The relationship between bindings and instances must be durably persisted to check the number of active consumers.

## 12. Security during binding

Binding is the credential issuance boundary, so the principle of least privilege must be applied:

1. Authenticate the platform and verify authorization to call OSB endpoints.
2. Validate tenant context, instance ID, and consumer identity.
3. Grant permissions only on the resources and operations needed by the consumer.
4. Generate random credentials using a cryptographically secure random source; do not use guessable IDs as passwords.
5. Transmit credentials over TLS and return them only in the binding response.
6. Do not write credentials, request parameters, or provider responses to logs/traces/metrics.
7. Encrypt secrets at rest and restrict read access to secret references.
8. Revoke credentials on unbind or when the binding is invalidated per policy.
9. Record audit events containing binding ID, instance ID, consumer, timestamp, and outcome without recording secret values.

If the platform provides `context`, the broker can use it to enforce rules per platform, organization, or space. However, the context must be tied to the authenticated caller; do not trust an arbitrary `tenant_id` field submitted in the request body.

## 13. Common errors and how to handle them

| Scenario | Handling |
|---|---|
| Instance does not exist | Return a resource not found error per OSB API mapping. |
| Service/plan does not match instance | Reject the request, do not create credentials. |
| Service is not bindable | Return the appropriate error; do not call the provider. |
| Instance is deprovisioning | Reject new bindings to avoid granting access to a resource about to be deleted. |
| Binding ID already exists with same consumer | Handle idempotently and return the recorded result. |
| Binding ID already exists with different consumer | Return a conflict error, do not overwrite. |
| Provider timeout with unknown user creation state | Look up by binding ID/idempotency key before retrying. |
| Credential store unavailable | Do not return success unless credentials can be safely stored/recovered. |
| Invalid bind parameters | Return a sanitized validation error without echoing secrets. |

Errors returned to the platform must follow the OSB API status codes and error schema for the supported version. Do not include raw exception messages, passwords, tokens, or provider response bodies in `description`.

## 14. Testing CreateServiceInstanceBindingRequest

Testing should cover request mapping, business logic, provider adapters, and responses:

- Requests with valid instance/service/plan create the binding properly.
- `bind_resource.app_guid` is normalized into the consumer identity.
- Legacy requests with only `app_guid` are handled per compatibility policy.
- If the service is non-bindable or the instance is not in an allowed state, the provider is not called.
- Parameters are validated against schema and plan.
- Response contains the expected credentials or corresponding binding response fields.
- Credentials do not appear in logs or exceptions.
- Retrying with the same binding ID does not create additional credentials.
- Same binding ID with a different consumer is rejected.
- Two concurrent requests for the same binding ID do not create duplicate side effects.
- An instance currently deprovisioning does not accept new bindings.
- Unbind revokes only that binding's credentials and does not affect other bindings.

Example service test with Reactor:

```java
@Test
void createsBindingForValidConsumer() {
    CreateServiceInstanceBindingRequest request = validBindingRequest(
            "instance-123", "binding-456", "postgres-service", "postgres-small");

    StepVerifier.create(bindingService.createServiceInstanceBinding(request))
            .assertNext(response -> {
                assertEquals("orders_app_a", response.getCredentials().get("username"));
                assertTrue(response.getCredentials().containsKey("password"));
            })
            .verifyComplete();

    verify(provider).createCredential(eq("binding-456"), any());
}
```

This is an illustrative test; fixtures, response accessors, and mock providers must be adapted to the project's actual API. Add retry tests and log inspection using a dummy secret sentinel to prove passwords are not leaked.

## 15. Integration with Cloud Foundry and Kubernetes

With **Cloud Foundry**, the platform manages bindings between service instances and applications within an organization/space. When a user binds a service to an app, the platform sends an OSB request containing the corresponding consumer identifier and context. The broker creates credentials, returns the response, and Cloud Foundry supplies the binding information to the application through the platform's environment/service binding mechanism. On unbind, the broker revokes that binding's credentials.

With **Kubernetes**, an OSB API integration component or service binding controller is required to forward binding requests to the broker. After receiving the response, the controller can place credentials into a Kubernetes Secret or an appropriate workload binding mechanism. Do not assume every cluster natively understands OSB responses or automatically creates Secrets; behavior depends on the deployed controller and configuration. Secrets must have clear RBAC, namespace scoping, and rotation/retention policies.

On both platforms, the broker remains responsible for creating and revoking credentials on the provider side. The platform delivers credentials to the workload, but does not replace authorization or binding lifecycle logic in the broker.

## 16. Pre-deployment checklist

- The service advertises `bindable: true` only when a binding creation implementation exists.
- The PUT endpoint verifies instance, service, plan, consumer, and state.
- `CreateServiceInstanceBindingRequest` is used as mapped input from the OSB API; the service still validates the data.
- `bind_resource` and `app_guid` are handled according to explicit compatibility rules.
- Binding ID has a unique constraint and is used as an idempotency key.
- Per-consumer credentials follow least privilege and can be revoked.
- The response contains only appropriate binding fields, with no internal secrets or administrative credentials.
- Retries and concurrent requests do not create multiple credentials.
- Logs, traces, metrics, and error responses do not contain secrets.
- Unbind revokes the exact binding; deprovision handles remaining bindings per policy.
- Tests cover happy paths, errors, retries, concurrency, secret redaction, and consumer mismatches.

`PUT service binding` is the transition point from a provisioned service instance to a link that an application can use. When the broker handles `CreateServiceInstanceBindingRequest` by thoroughly verifying the instance and consumer, creating least-privilege credentials, persisting bindings durably, and returning responses compliant with the OSB API contract, bind/unbind operations can run independently per consumer without affecting other applications using the same service instance.
