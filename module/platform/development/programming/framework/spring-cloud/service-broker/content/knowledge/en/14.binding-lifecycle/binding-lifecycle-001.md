# `bindings_retrievable` and GET service binding

When a platform creates a service binding, the broker typically returns connection details or credentials for the application to use the service instance. Situations may arise where the platform needs to retrieve binding information again: the initial response was lost, the platform is recovering data after an incident, or consumer configuration needs to be restored. The Open Service Broker API (OSB API) provides the `GET` endpoint to retrieve an existing service binding and the `bindings_retrievable` catalog field for the broker to advertise this capability.

With Spring Cloud Service Broker, supporting binding retrieval requires the broker to manage response data throughout the binding lifecycle. In particular, if the response contains a password or token provided only once by the provider, the broker must have a way to store and return it securely. If binding data cannot be reliably retrieved, the broker should not advertise `bindings_retrievable: true`.

## 1. Why is service binding retrieval needed?

A service instance can have multiple bindings. For example, the database `db-prod-17` is bound to `orders-api` and `billing-worker`. When creating a binding, the broker provisions a dedicated principal and returns credentials to the platform. The platform stores that information and injects it into the application's runtime environment.

After some time, the platform may need to retrieve a binding again because:

- The platform lost the `PUT` response due to a dropped connection after the broker had already created the binding.
- The platform is restoring its control plane or binding data from a backup.
- The platform needs to resynchronize stored binding information with the broker.
- An operational process needs to read the connection details of an existing binding.

If the broker only supports `PUT` and `DELETE`, the platform has no standard OSB endpoint to re-read the created binding response. When the broker supports retrieve, the platform can call `GET` with the service instance ID and binding ID to receive the corresponding data.

Binding retrieval is a read operation. It does not create a new binding, provision a new principal, rotate a password, or change the service instance configuration. Any credential change must go through a separate, controlled process to avoid desynchronization between the broker, platform, and application.

## 2. `bindings_retrievable` in the catalog

`bindings_retrievable` is a boolean field at the service definition level in the OSB API catalog. This field indicates whether the broker supports the retrieve service binding endpoint.

Example:

```json
{
  "services": [
    {
      "id": "postgresql-service-v1",
      "name": "postgresql",
      "description": "Managed PostgreSQL service",
      "bindable": true,
      "bindings_retrievable": true,
      "plans": [
        {
          "id": "postgresql-standard-v1",
          "name": "standard",
          "description": "For production applications"
        }
      ]
    }
  ]
}
```

Meaning of the fields:

- `bindable` indicates whether the service supports creating service bindings.
- `bindings_retrievable` indicates whether the broker supports retrieving data for an already created binding via the GET endpoint.

`bindings_retrievable` does not mean every binding can be read publicly. The endpoint must still authenticate the caller and verify that the binding belongs to the right platform instance, service instance, and binding ID. This is a capability advertised in the catalog, not an authorization mechanism.

If the broker advertises `bindings_retrievable: true`, it must implement the corresponding retrieve endpoint and return valid binding data. If the broker does not support it or cannot safely provide the response again, omit the field or set it to `false` according to the OSB API version and how the platform handles the default value. Do not advertise `true` merely because the application can read internal binding metadata.

### 2.1. Distinction from `instances_retrievable`

Two capabilities have similar names but retrieve two different types of objects:

| Capability | Object | Endpoint |
|---|---|---|
| `bindings_retrievable` | Service binding | `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}` |
| `instances_retrievable` | Service instance | `GET /v2/service_instances/{instance_id}` |

A broker may support one or both. Supporting GET service instance does not automatically mean the broker supports GET service binding. The catalog must advertise only the capabilities actually implemented.

## 3. The GET service binding endpoint

The OSB API uses the path:

```text
GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}
```

The request usually includes the `service_id` and `plan_id` query parameters to identify the service and plan associated with the binding:

```http
GET /v2/service_instances/db-prod-17/service_bindings/orders-api-binding?service_id=postgresql-service-v1&plan_id=postgresql-standard-v1 HTTP/1.1
Host: broker.example.com
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>
```

The request has no body. The broker needs to:

1. Authenticate the platform/caller using the configured security mechanism.
2. Identify the platform instance and tenant scope of the request.
3. Look up the binding by a scoped key, such as `(platform_instance_id, service_instance_id, binding_id)`.
4. Verify that the binding belongs to the specified service instance, `service_id`, and `plan_id`.
5. Verify that the binding is in a retrievable state, not partially created or already unbound.
6. Return the stored binding response or equivalent data recovered securely.

GET is a read operation and should complete synchronously. It does not use `accepts_incomplete` to create a new provisioning operation. If the binding data is in the middle of creation or partial revocation, the broker must return a status/error appropriate to the API contract and actual state, rather than returning an incomplete response as if the binding were ready.

### 3.1. Response for an application binding

For an application binding, the response typically contains a broker-defined `credentials` object:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "credentials": {
    "hostname": "postgres.internal.example",
    "port": 5432,
    "database": "orders",
    "username": "orders_app_42",
    "password": "<stored-secret>",
    "sslmode": "verify-full"
  }
}
```

The keys in `credentials` depend on the service type. For a message broker, the response might contain an endpoint, username, password, virtual host, or topic details. The OSB API does not enforce a common credentials schema across all brokers.

### 3.2. Response for a route binding

For a route binding, the response may contain `route_service_url`:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "route_service_url": "https://route-proxy.example.net/instances/edge-security-01"
}
```

`route_service_url` is the route service address provisioned by the broker for the binding. GET must return the exact information the platform needs to restore the route-service integration. The broker should not generate a new endpoint on each GET because the router may continue using the old URL.

A binding response may also contain service-type-specific fields such as `syslog_drain_url`, `volume_mounts`, `parameters`, or `metadata` when applicable. When retrieving, preserve the same response structure that the broker provided when creating the binding.

## 4. Consistency between PUT and GET

GET service binding must represent the binding that was created earlier. The platform must receive back the data associated with that exact binding ID, not a new binding with the same name.

A safe implementation rule is to persist the binding response after the provider succeeds and before the broker returns a successful response to the platform. When GET is called, the broker reads that record and constructs the corresponding response.

Lifecycle example:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant S as Provider Service
    participant DB as Binding Store

    P->>B: PUT service binding
    B->>S: Create principal and credentials
    S-->>B: Principal + credentials
    B->>DB: Save binding response securely
    B-->>P: 201 Created + credentials
    Note over P,B: Later, the platform needs to restore data
    P->>B: GET service binding
    B->>DB: Read binding response
    DB-->>B: Stored credentials
    B-->>P: 200 OK + same binding data
```

If the provider displays the password only once, the broker must decide how to store it before advertising `bindings_retrievable`. It can encrypt the response at the application layer with a securely managed key, or store the secret in a secret manager and store only the reference in the binding record. Hashing the password is not sufficient if the broker needs to return the password itself to the platform.

### 4.1. Do not regenerate credentials in GET

A common mistake is having GET call `createCredentials()` again and return a new password. This causes the credentials in the platform to differ from the credentials stored by the broker/provider, which can break connections for existing applications.

GET must return the data associated with the existing binding. If the system needs to rotate credentials, design a dedicated rotation workflow, update the provider and platform in a controlled order, and then persist the new state. Do not use the retrieve operation as a side effect to alter access permissions.

### 4.2. Handling cases where the old response can no longer be retrieved

If the broker no longer has the original secret and the provider cannot return it again, the broker must not generate a random value and pretend it is the original response. Options depend on the service design:

- Store encrypted credentials right when creating the binding.
- Store secrets in a dedicated vault and retrieve them by reference.
- If the provider supports credential retrieval, fetch the exact credentials associated with the binding.
- If only rotation is possible, perform a dedicated rotation workflow and ensure the platform is updated before returning the new data.
- If the broker cannot satisfy the retrieve contract, do not advertise the `bindings_retrievable` capability for that service.

## 5. Data design for binding retrieval

The binding store must keep metadata to identify the exact object and the response to restore the data. A suggested model:

| Field | Purpose |
|---|---|
| `platform_instance_id` | Platform scope |
| `service_instance_id` | Service instance containing the binding |
| `binding_id` | Binding ID sent by the platform |
| `service_id` | Service definition |
| `plan_id` | Plan of the instance at binding time |
| `consumer_type` | `APPLICATION` or `ROUTE` per the internal model |
| `app_guid` / `route` | Corresponding consumer |
| `provider_binding_id` | Principal or resource ID at the provider |
| `response_payload_encrypted` | Encrypted binding response if it needs to be stored verbatim |
| `credential_ref` | Secret manager reference |
| `state` | `CREATING`, `READY`, `UNBINDING`, `DELETED`... |
| `created_at`, `updated_at` | Creation and update timestamps |

This is an internal model, not a mandatory OSB API schema. For multi-platform systems, the unique key should include platform instance, service instance, and binding ID to avoid collisions. Do not use `binding_id` alone as a global key if platforms can create the same ID in two different scopes.

### 5.1. Store the response or reconstruct from canonical data?

There are two implementation approaches:

| Approach | Advantages | Control points |
|---|---|---|
| Store encrypted response | Can return the exact structure and values originally created | Protect sensitive data, version the payload, and manage encryption keys |
| Store canonical data and construct response | Easy to query, internal schema can evolve | Mapper must reconstruct the exact binding data without generating new credentials |

The two approaches can be combined: store structured metadata, store the secret in a secret manager, and use a mapper to build the response. Whichever approach is chosen, the GET result must reflect the actual binding rather than reading the current plan configuration to infer credentials for an old binding.

### 5.2. Consistency during binding creation

Creating a binding usually has side effects on both the provider and the broker database. A case can occur where the provider creates the user successfully, but the broker stops before saving the binding record. To recover:

1. Create a binding intent in the `CREATING` state with a stable idempotency key.
2. Call the provider to create the principal/credentials.
3. Save the provider resource ID and response/secret reference.
4. Transition the binding to `READY` inside a transaction.
5. Only return a successful binding creation response after the data required for retrieval has been durably persisted.

If the process stops midway through these steps, a retry must look up the provider resource by binding key or idempotency key before creating a new one. GET only returns bindings in the `READY` state; a binding in `CREATING` must be completed or handled according to its actual state.

## 6. Securing the GET service binding endpoint

GET does not modify resources, but it can return passwords, tokens, or URLs containing sensitive information. Therefore, this endpoint must be protected like a secret-reading API:

- Authenticate the broker client/platform using the configured mechanism, such as HTTP Basic over TLS or mutual TLS.
- Verify that the caller is authorized for the exact `platform_instance_id` and service instance.
- Look up the binding with full platform, instance, and binding ID scope.
- Verify that `service_id` and `plan_id` match the stored binding.
- Do not treat the binding ID as a credential; an unguessable ID does not replace authorization.
- Do not log, trace, or emit metrics containing credentials or the full GET response.
- Restrict secret manager read permissions to the broker's service account.
- Use encryption when storing sensitive responses and manage encryption key rotation.
- Avoid caching responses containing secrets at a gateway or shared cache; if internal caching is strictly required, restrict its scope and time-to-live.
- Do not return bindings that have been unbound or belong to another instance.

For route bindings, `route_service_url` may contain tokens or sensitive routing information. Apply protection policies equivalent to credentials. When GET is called repeatedly, do not log the full URL.

## 7. Implementing GET binding with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions for applications to implement binding business logic. Depending on the library version, retrieving a service binding may be represented by a method handling `GetServiceInstanceBindingRequest` and returning `GetServiceInstanceBindingResponse` in the binding service. Check the actual dependency's API before choosing synchronous or reactive signatures.

Example domain service separating the binding read logic:

```java
public record BindingKey(
        String platformInstanceId,
        String serviceInstanceId,
        String bindingId
) {}

@Service
public class BindingRetrievalService {

    private final BindingRepository repository;
    private final BindingSecretStore secretStore;
    private final BindingResponseMapper responseMapper;

    public BindingRetrievalService(
            BindingRepository repository,
            BindingSecretStore secretStore,
            BindingResponseMapper responseMapper) {
        this.repository = repository;
        this.secretStore = secretStore;
        this.responseMapper = responseMapper;
    }

    public BindingResponse retrieve(BindingKey key, String serviceId, String planId) {
        BindingRecord binding = repository.findReady(key)
                .orElseThrow(BindingNotFoundException::new);

        if (!binding.getServiceId().equals(serviceId)
                || !binding.getPlanId().equals(planId)) {
            throw new BindingNotFoundException();
        }

        Map<String, Object> credentials = secretStore
                .loadCredentials(binding.getCredentialRef());

        return responseMapper.toResponse(binding, credentials);
    }
}
```

This is illustrative domain code. `BindingKey` must be constructed from the authenticated platform context, not taken from arbitrary client-supplied `platformInstanceId` values. `findReady` only returns bindings that were created successfully. When no binding exists within the proper scope, the adapter maps the exception to the appropriate OSB error.

### 7.1. Adapter for Spring Cloud

The framework adapter can accept the request model, read the binding, and map it to the response model:

```java
@Service
public class BrokerBindingService implements ServiceInstanceBindingService {

    private final BindingRetrievalService retrievalService;

    public BrokerBindingService(BindingRetrievalService retrievalService) {
        this.retrievalService = retrievalService;
    }

    // Illustrative signature; verify request/response types according to the library version.
    public GetServiceInstanceBindingResponse getServiceInstanceBinding(
            GetServiceInstanceBindingRequest request) {

        BindingResponse binding = retrievalService.retrieve(
                new BindingKey(
                        request.getPlatformInstanceId(),
                        request.getServiceInstanceId(),
                        request.getBindingId()),
                request.getServiceDefinitionId(),
                request.getPlanId());

        return GetServiceInstanceBindingResponse.builder()
                .credentials(binding.credentials())
                .routeServiceUrl(binding.routeServiceUrl())
                .build();
    }
}
```

This snippet illustrates the adapter's responsibilities and does not claim that every version of Spring Cloud Open Service Broker has the exact same getter names, builders, or method signatures. With reactive APIs, domain retrieval can be wrapped in a `Mono`; avoid calling a blocking secret store on the event loop. If the framework does not automatically enable the retrieve endpoint, inspect auto-configuration and register the handler corresponding to the catalog capability.

### 7.2. Advertising the capability in the catalog

The catalog service should only set `bindings_retrievable(true)` once the GET endpoint is implemented and can return data for valid bindings:

```java
ServiceDefinition service = ServiceDefinition.builder()
        .id("postgresql-service-v1")
        .name("postgresql")
        .description("Managed PostgreSQL service")
        .bindable(true)
        .bindingsRetrievable(true)
        .plans(List.of(standardPlan))
        .build();
```

Builder names are shown following the API model; verify the actual methods in your dependency version. If the broker cannot store or recover credentials, do not enable this capability for that service. For a catalog with multiple services, the capability should be configured per service definition based on actual support.

## 8. Coordinating GET with Unbind and deprovision

GET must reflect the binding lifecycle state. When a binding is `UNBINDING`, the broker should not return credentials as if the binding were still operating normally if the provider has already started revoking the principal. When a binding is `DELETED`, GET must not restore or recreate the binding.

Internal state flow can look like this:

```mermaid
stateDiagram-v2
    [*] --> CREATING
    CREATING --> READY: provider creation succeeds and response is saved
    CREATING --> FAILED: binding creation fails
    READY --> UNBINDING: receive DELETE binding
    UNBINDING --> DELETED: provider revocation succeeds
    UNBINDING --> UNBIND_FAILED: provider error
    UNBIND_FAILED --> UNBINDING: retry/reconciliation
    DELETED --> [*]
```

GET only returns a response for the `READY` state. For `UNBINDING` or `UNBIND_FAILED`, the broker needs a clear policy on whether the binding is still valid or partially revoked. For `DELETED`, return a binding-not-found error according to the OSB API contract.

When a service instance is being deprovisioned, the broker must coordinate the binding lifecycle before or during the instance revocation process. Do not return fresh credentials from GET if the service instance has already been revoked or is in a state that no longer permits access. Deprovisioning a service instance must not drop binding records needed for cleanup and auditing.

## 9. Testing `bindings_retrievable`

Integration tests should verify both catalog capabilities and GET data:

1. The catalog returns `bindings_retrievable: true` only when the GET endpoint is enabled.
2. GET with a valid service instance and binding ID returns `200 OK` with the corresponding binding response.
3. An application binding returns the exact stored credentials; no new user or password is created.
4. A route binding returns the exact provisioned `route_service_url`; no new endpoint is created.
5. GET with a non-existent binding ID returns the appropriate not-found error.
6. GET with a mismatched service ID or plan ID does not return data for another binding.
7. A caller from another platform instance cannot read the binding.
8. A binding in `CREATING` is not returned as a `READY` binding.
9. A binding in `UNBINDING` or `DELETED` follows the state policy and does not expose revoked credentials.
10. After a broker restart, the binding can still be retrieved because the response/secret reference is durably persisted.
11. If the provider creates credentials but the broker crashes before commit, a retry recovers the same binding instead of creating a duplicate principal.
12. Secrets are encrypted or fetched from a secret manager; they do not appear in logs or traces.
13. When secrets cannot be recovered, the catalog does not advertise the retrieve capability for that service.
14. GET is a read operation: calling it multiple times does not change the binding state or rotate credentials.

## 10. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Advertising `bindings_retrievable=true` without implementing GET | Platform calls the endpoint and receives an error | Only advertise the capability after the endpoint is working |
| Confusing with `instances_retrievable` | Platform misunderstands which object type can be retrieved | Advertise capabilities separately for bindings and instances |
| GET generates new credentials | Running applications may lose connectivity | Return the data associated with the created binding |
| Storing only password hashes | Cannot recover credentials for the response | Store encrypted values or a secret manager reference |
| GET looks up only by binding ID | Risk of exposing bindings from another platform | Use a scoped key of platform + instance + binding |
| Returning a partially created binding | Platform receives incomplete data | Only retrieve bindings in the ready state |
| GET returns a response after unbind | Revoked credentials are re-issued | Check the binding lifecycle before returning |
| Caching responses containing secrets at a gateway | Secrets may persist outside controlled scope | Disable shared caching or use strictly protected private caching |
| Enabling the capability for all services when only one supports it | Catalog over-promises | Configure the capability per service definition |

## 11. Conclusion

`bindings_retrievable` tells the platform whether the broker can return data for an already created service binding via the `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}` endpoint. When advertising this capability, the broker must authenticate the caller, look up the exact binding within the platform scope, return the response associated with the existing binding, and protect credentials as secret data. GET must be a read operation, never creating a new principal or automatically rotating credentials. With Spring Cloud Service Broker, durably persist binding metadata and secret references during binding creation, implement a retrieve handler suitable for your library version, and only enable `bindings_retrievable` when data can be consistently recovered throughout the binding lifecycle.
