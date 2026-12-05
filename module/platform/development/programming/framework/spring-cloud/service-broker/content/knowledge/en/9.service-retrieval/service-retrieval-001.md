# instances_retrievable and Conditions for Supporting GET Service Instance

The Open Service Broker API (OSB API) allows a platform to read back information about a previously created service instance via the `GET /v2/service_instances/{instance_id}` endpoint. The platform only expects a broker to handle calls to this endpoint when the corresponding service advertises the `instances_retrievable: true` capability in its catalog. Therefore, enabling this capability is a contract commitment: the broker must be able to locate the right instance, verify the service and plan, and return consistent information conforming to the OSB API schema.

In the `SPRING_CLOUD_SERVICE_BROKER` module, this capability needs to be connected from the catalog to the lifecycle data that the broker persists during provisioning or updating. The retrieval endpoint is a read operation; it helps the platform and operational tools look up an instance's configuration, but it does not replace the `last_operation` endpoint, does not create resources, and does not return binding credentials. A broker should only advertise this capability when the implementation can reliably fulfill it across every replica and every environment where the catalog is served.

## 1. Meaning of instances_retrievable

`instances_retrievable` is a capability attribute at the service definition level in the catalog. It tells the platform whether the broker supports retrieving information about service instances belonging to that service.

- `true`: the broker commits to supporting `GET /v2/service_instances/{instance_id}` for that service and must process requests according to the OSB API.
- `false` or omitted: the platform must not assume the broker supports the retrieval endpoint for that service.
- The capability is advertised per service, not as an individual flag per instance. All plans belonging to the service must have consistent retrieval handling.
- Enable it only after the broker has implemented storage, querying, authorization, response mapping, and testing for the endpoint.

Example of a catalog fragment:

```json
{
  "services": [
    {
      "id": "postgres-service-id",
      "name": "managed-postgresql",
      "description": "Managed PostgreSQL service",
      "bindable": true,
      "instances_retrievable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "postgres-small-plan",
          "name": "small",
          "description": "PostgreSQL for small workloads"
        }
      ]
    }
  ]
}
```

In this example, the platform can use the advertised service ID and plan ID to call retrieval for an instance. If the broker supports GET on some services but not others, the capability must accurately reflect each service definition.

### Distinguishing from Other Capabilities

| Capability | Scope | Meaning |
|---|---|---|
| `instances_retrievable` | Service instance | Allows the platform to retrieve service instance information. |
| `bindings_retrievable` | Service binding | Allows the platform to retrieve binding information if supported by the broker. |
| `plan_updateable` | Service | Indicates whether the service supports plan updates. |
| `bindable` | Service | Indicates whether a service instance can be bound to an application/consumer. |

`instances_retrievable: true` does not automatically enable `bindings_retrievable`, does not mean the service supports plan updates, and does not prove that the instance is healthy. Each capability describes a separate contract and should only be advertised when the corresponding endpoint or behavior has been implemented.

## 2. When Does the Platform Need GET Service Instance?

The platform may need to read back instance information in situations such as:

- Synchronizing service instance information with the broker after platform data recovery or re-establishing connectivity.
- Displaying an instance's configuration details in an admin UI or support tool.
- Cross-checking the service ID, plan ID, and configuration parameters stored by the broker.
- Supporting operational workflows that need to read the configuration state recorded by the broker.
- Performing subsequent management operations based on the retrieved information.

This endpoint is not a health check API for a database or provider. If it is necessary to know whether an external resource is reachable, the broker must have a separate health check or reconciliation mechanism. GET service instance returns information under the retrieval contract and does not necessarily perform deep queries to every infrastructure component on each call.

## 3. HTTP Contract of GET Service Instance

The endpoint has the form:

```http
GET /v2/service_instances/{instance_id}?service_id={service_id}&plan_id={plan_id} HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Authorization: Basic <broker-credentials>
Accept: application/json
```

Where:

- `{instance_id}` is the service instance identifier assigned by the platform during provisioning.
- `service_id` is the service ID the platform used to create the instance.
- `plan_id` is the plan ID used for the instance according to the information sent by the platform in the retrieval request.
- `X-Broker-API-Version` specifies the OSB API version the platform is using.
- Broker credentials are sent using the authentication mechanism configured when registering the broker.

The broker must authenticate the caller and verify the identifiers in the request against the instance record. It must not rely solely on `instance_id` and ignore `service_id` or `plan_id`; nor should it trust query parameters as proof that the caller has permission to access the instance.

### Successful Response

When the instance is found and the request is verified as valid, the broker returns `200 OK` with JSON describing the service instance according to the OSB API contract. Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "service_id": "postgres-service-id",
  "plan_id": "postgres-small-plan",
  "parameters": {
    "storage_gb": 20,
    "region": "ap-southeast-1"
  },
  "dashboard_url": "https://console.example.com/instances/instance-123"
}
```

`service_id` and `plan_id` identify the instance's service and plan. `parameters` may be returned to describe the configuration used when creating the instance, within the scope of the schema and data that the broker can safely provide. `dashboard_url` may be returned if the broker has an appropriate management page for the instance. Only return fields defined by the supported OSB API version; do not invent internal status fields or provider data outside the contract.

The broker must ensure the returned data has a clear origin from the persisted instance record. If the broker did not store a parameter from provisioning time and cannot reliably reconstruct it, it should not fabricate a value based on the current plan configuration.

## 4. Prerequisites Before Enabling the Capability

Before advertising `instances_retrievable: true`, at least the following conditions must be met:

1. **Durable identifiers:** the broker persists `service_instance_id`, `service_id`, `plan_id`, and external resource keys upon successful provisioning.
2. **Retrieval data:** the broker persists or can safely reconstruct allowed attributes, such as non-sensitive parameters and dashboard URL.
3. **Accurate lookup:** the broker can look up the instance by ID and verify the service/plan in the request.
4. **Consistency:** every broker replica reads from the same data source or a consistent snapshot.
5. **Security:** only authorized platforms can call the endpoint; responses do not expose credentials, tokens, or other tenants' data.
6. **Error handling:** nonexistent instances, mismatched request identifiers, or dependency failures are mapped to appropriate OSB API responses.
7. **Compatibility:** legacy service/plan IDs remain recognized for instances created before catalog updates.
8. **Testing:** tests exist for success, not-found, wrong service/plan, sensitive data exclusion, and concurrent access scenarios.

If any core prerequisite is missing, keep the capability disabled until the endpoint is complete. Advertising `true` while the endpoint returns `404` for every instance or only works on one replica violates the commitment to the platform.

## 5. What Data Should Be Stored for Retrieval?

A broker cannot return information it never stored or cannot safely reconstruct. Therefore, designing persistence right from the provisioning step is critical.

An instance record may contain the following internal fields:

| Internal Field | Purpose |
|---|---|
| `instance_id` | Service instance key assigned by the platform. |
| `service_id` | Identifier of the provisioned service. |
| `plan_id` | Identifier of the selected plan. |
| `tenant_context` | Authenticated and normalized organization/space or context. |
| `parameters_json` | Normalized non-sensitive parameters, if they need to be returned. |
| `secret_reference` | Secret store reference if workers still need a secret; never store raw secrets here. |
| `external_resource_id` | Database, queue, or resource ID created by the provider. |
| `dashboard_url` | Dashboard address created or verified by the broker. |
| `lifecycle_state` | Internal business state of the instance. |
| `created_at`, `updated_at` | Creation and update timestamps. |

Not all internal fields are returned in the GET response. `external_resource_id`, tenant context, worker state, secret references, and provider data are typically internal-only. The response should only contain fields permitted by the OSB API and needed by the platform.

### Storing a Snapshot Instead of Inferring from the Current Catalog

Suppose an instance was created with plan `postgres-small-v1` and 20 GB of storage. Later, the catalog renames the plan to `starter` and changes the default plan configuration to 30 GB. If retrieval simply reads the current plan configuration, the broker might return 30 GB for an instance that actually still has 20 GB.

Therefore, the broker should store a snapshot of the parameters or configuration applied during provisioning. The catalog describes current offerings; the instance record describes the actual choices used for that instance. The two datasets are related but cannot substitute for one another.

## 6. Distinguishing Retrieval from last_operation and Binding Retrieval

These endpoints serve different purposes:

| Endpoint | Question Answered | Primary Data |
|---|---|---|
| `GET /v2/service_instances/{id}` | With what service/plan and configuration was the instance provisioned? | Service ID, plan ID, and instance information allowed to be returned. |
| `GET /v2/service_instances/{id}/last_operation` | What state is the latest provision/update/deprovision operation in? | `in progress`, `succeeded`, `failed`, and a safe description. |
| `GET /v2/service_instances/{id}/service_bindings/{binding_id}` | With what information was the binding created? | Binding information according to the corresponding capability and contract. |

Do not use `last_operation` to replace GET instance. An instance may have been provisioned long ago and no longer have a running operation, yet the platform may still need to read back the instance details. Conversely, GET instance is not the place to return the progress of an ongoing operation.

Similarly, service instance retrieval does not return credentials for individual bindings. Credentials belong to the binding boundary and have their own security policies. If the broker supports binding retrieval, it must advertise and implement the corresponding capability; do not extend the instance response to include passwords or tokens of every consumer.

## 7. Processing Flow in the Broker

A safe and controllable GET flow can consist of:

1. Spring Cloud Open Service Broker receives the OSB request and converts it into a request object.
2. The broker authenticates the platform, validates the API version, and extracts `instance_id`, `service_id`, and `plan_id`.
3. The business service looks up the instance record in the repository.
4. It verifies that the instance exists and that the service/plan IDs in the request match the record.
5. It maps the stored data to the response model, stripping internal fields and secrets.
6. It returns a synchronous `200 OK` response; if an error occurs, it maps it according to the OSB API contract.

Sequence diagram:

```mermaid
sequenceDiagram
    autonumber
    participant Platform
    participant OSB as Spring Cloud OSB Controller
    participant Service as Instance Retrieval Service
    participant Repo as Instance Repository

    Platform->>OSB: GET /v2/service_instances/{id}?service_id&plan_id
    OSB->>OSB: Authenticate + validate API version
    OSB->>Service: GetServiceInstanceRequest
    Service->>Repo: findById(instanceId)
    Repo-->>Service: Instance record
    Service->>Service: Verify serviceId/planId
    Service->>Service: Map safe response fields
    Service-->>OSB: GetServiceInstanceResponse
    OSB-->>Platform: 200 OK + instance details
```

Because GET is a read operation, it must not spawn background operations, change plans, issue credentials, or re-provision resources. If provider state reconciliation is needed, perform it via a separate reconciliation task and update the record through a controlled process; do not turn a retrieval request into an unexpected state-mutating operation.

## 8. Integration with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions for service instance operations. In versions with a reactive service API, the implementation can provide a retrieval method corresponding to `GetServiceInstanceRequest` and return `Mono<GetServiceInstanceResponse>`. Method names, packages, and builders may vary depending on the library version; use the exact API declared by the project.

Illustrative example for a reactive service layer:

```java
import reactor.core.publisher.Mono;

public class BrokerServiceInstanceService implements ServiceInstanceService {

    private final ServiceInstanceRepository repository;

    public BrokerServiceInstanceService(ServiceInstanceRepository repository) {
        this.repository = repository;
    }

    @Override
    public Mono<GetServiceInstanceResponse> getServiceInstance(
            GetServiceInstanceRequest request
    ) {
        return repository.findById(request.getServiceInstanceId())
                .switchIfEmpty(Mono.error(
                        new ServiceInstanceNotFoundException(request.getServiceInstanceId())
                ))
                .flatMap(instance -> {
                    if (!instance.getServiceId().equals(request.getServiceDefinitionId())
                            || !instance.getPlanId().equals(request.getPlanId())) {
                        return Mono.error(new ServiceInstanceRequestMismatchException());
                    }

                    return Mono.just(GetServiceInstanceResponse.builder()
                            .serviceDefinitionId(instance.getServiceId())
                            .planId(instance.getPlanId())
                            .parameters(instance.getPublicParameters())
                            .dashboardUrl(instance.getDashboardUrl())
                            .build());
                });
    }
}
```

This is an example of processing structure; repository names, exceptions, getters, and builders must be adapted to the application's model and Spring Cloud Open Service Broker version. Do not put `secret_reference`, passwords, tokens, or external provider credentials into `getPublicParameters()`.

### Advertising the Capability in the Catalog

When building a service definition, enable the retrieval capability using the builder API of the library version in use. Illustrative example:

```java
ServiceDefinition service = ServiceDefinition.builder()
        .id(CatalogIds.POSTGRES_SERVICE)
        .name("managed-postgresql")
        .description("Managed PostgreSQL service")
        .bindable(true)
        .instancesRetrievable(true)
        .planUpdateable(true)
        .plans(plans)
        .build();
```

The builder method `instancesRetrievable` represents the capability in the service definition model; verify the exact API for your dependency version. Only configure `true` when the service retrieval implementation is registered and operational. If the catalog builder advertises the capability without a corresponding service handler, the platform may send requests that the broker cannot process.

## 9. Verifying Identifiers and Access Permissions

A GET request contains multiple identifiers, but only some serve as the lookup key. The broker must verify the relationship between them:

- `instance_id` must exist in the broker's state store.
- `service_id` in the query must match the stored service ID.
- `plan_id` in the query must match the plan ID associated with the instance under OSB API rules.
- The caller must be an authorized platform or client according to the broker configuration.
- If the system supports multi-tenancy, the instance record must be bound to the authenticated tenant context; do not take the tenant from arbitrary query parameters.

For example, a request with `instance_id=instance-123` and `service_id=redis-service-id` when the stored record is PostgreSQL must be treated as an invalid request according to OSB API error mapping. Never return PostgreSQL details simply because the instance ID exists; doing so can leak information across services or tenants.

Avoid overly specific distinctions in public error messages between "instance does not exist" and "caller lacks permission" if that facilitates ID enumeration. Responses must still conform to OSB API status codes and schemas, while descriptions should avoid exposing internal information.

## 10. Protecting Sensitive Data in the Response

Service instance retrieval is a read endpoint, but that does not mean the broker is allowed to return everything it persisted. In particular, provisioning parameters may contain passwords, tokens, or private keys.

- Do not return binding credentials, database passwords, API tokens, private keys, or internal secret references.
- Only return parameters that are safe to disclose and necessary to describe the instance configuration.
- If secrets must be retained for asynchronous workers, store them in a secret manager and keep only an internal reference.
- Do not return raw provider responses, stack traces, or internal resource IDs if they are sensitive or outside the contract.
- Do not log the entire response if it could contain tenant data or sensitive information.
- If a dashboard URL contains an access token, do not return that URL as a bearer secret; use a secure URL with proper authentication or omit the field.

Example internal record:

```json
{
  "instance_id": "instance-123",
  "service_id": "postgres-service-id",
  "plan_id": "postgres-small-plan",
  "public_parameters": {
    "storage_gb": 20,
    "region": "ap-southeast-1"
  },
  "secret_reference": "vault://broker/instances/instance-123/admin-password",
  "external_resource_id": "db-9a82",
  "lifecycle_state": "AVAILABLE"
}
```

The retrieval response should only use `service_id`, `plan_id`, and public fields permitted by the OSB API. `secret_reference`, `external_resource_id`, and `lifecycle_state` are internal data in this example; do not copy the entire persistence record into the response DTO.

## 11. Consistency and Performance

The platform may call retrieval multiple times or across different replicas. The endpoint needs predictable read behavior:

- Use a durable repository or read model; do not store instances only in the memory of a single JVM.
- Ensure replicas read from the same data source or clearly synchronized data.
- Create an index on `instance_id` if the data store scales to a large size.
- Respond quickly from the stored instance snapshot; avoid sequentially calling multiple provider APIs unnecessarily.
- Do not update `updated_at`, status, or operations merely because a GET occurred.
- Do not use caching without clear invalidation that could cause the platform to read stale plans/parameters after a successful update.
- If read replicas with replication lag exist, consider reading from a consistent source for requests immediately following provisioning or updating.

GET retrieval is typically a synchronous request. If a query requires a long-running operation to recover data, redesign the read model or operational workflow; do not return `202` and invent a retrieval operation if the endpoint contract does not define that mechanism.

## 12. Error Handling and Not-Found States

The broker needs to classify errors rather than returning the same response for every situation:

| Situation | Expected Handling |
|---|---|
| Instance exists, service/plan match | Return `200 OK` with a valid response. |
| Instance does not exist | Return the resource-not-found error code specified by the OSB API and framework mapping. |
| `service_id` or `plan_id` does not match | Return an appropriate contract error; do not return another instance's data. |
| Unauthenticated or unauthorized caller | Reject according to the broker's security mechanism. |
| Database temporarily unreachable | Return an appropriate system error; do not pretend the instance does not exist. |
| Record missing required data or corrupted | Log the internal error safely and return a generic message with a correlation ID. |

Do not map a database timeout error to "instance not found"; doing so could lead the platform to mistakenly assume the resource was lost. Likewise, do not expose stack traces or driver exception messages in `description`.

When an instance has been successfully deprovisioned and the record is kept as a tombstone, the broker must apply a consistent policy: the endpoint must not return an active instance if the resource has been reclaimed. Tombstones can be retained for auditing, idempotency, and retry handling, but retrieval responses must adhere to OSB API lifecycle semantics.

## 13. Testing Capability and Retrieval Endpoint

Testing must cover both the catalog and the endpoint. A passing endpoint test alone is insufficient if the catalog does not advertise the capability; conversely, a catalog returning `true` without a working handler also fails.

Key test cases:

1. Catalog returns `instances_retrievable: true` for services with retrieval implemented.
2. Services that do not support retrieval do not advertise this capability.
3. GET with a valid instance ID and matching service/plan returns `200` with persisted data.
4. GET with a nonexistent instance ID returns the correct contract error code.
5. GET with a mismatched service ID or plan ID does not return instance data.
6. Sensitive parameters and secret references do not appear in the response.
7. GET does not invoke the provisioner to create resources, create operations, or mutate lifecycle state.
8. After a successful update, retrieval reflects the new snapshot/configuration per policy.
9. After deprovisioning, retrieval does not return the instance as an active resource.
10. Multiple replicas handling GET for the same instance return consistent data.
11. Repository or provider failures do not leak exception messages, SQL, URLs, or credentials.

Example response mapping test using JUnit at the service layer:

```java
@Test
void retrievesStoredInstanceWithoutSecrets() {
    ServiceInstance instance = new ServiceInstance(
            "instance-123",
            "postgres-service-id",
            "postgres-small-plan",
            Map.of("storage_gb", 20, "region", "ap-southeast-1"),
            "vault://internal/instance-123/password",
            "AVAILABLE"
    );
    when(repository.findById("instance-123")).thenReturn(Mono.just(instance));

    GetServiceInstanceRequest request = requestFor(
            "instance-123", "postgres-service-id", "postgres-small-plan");

    StepVerifier.create(service.getServiceInstance(request))
            .assertNext(response -> {
                assertEquals("postgres-service-id", response.getServiceDefinitionId());
                assertEquals("postgres-small-plan", response.getPlanId());
                assertEquals(20, response.getParameters().get("storage_gb"));
                assertFalse(response.toString().contains("vault://"));
            })
            .verifyComplete();
}
```

This test snippet is illustrative; constructors, builders, getters, and request creation must be adjusted to the actual model. In security tests, use a dummy sentinel string as a secret and verify it does not appear in JSON responses, logs, or traces. Never use production secrets in fixtures.

## 14. Environment Deployment and Platform Integration

Before enabling `instances_retrievable`, confirm that the target OSB API version and platform client support the capability. Catalogs may be cached; therefore, capability changes should be deployed synchronously with a catalog refresh plan.

With Cloud Foundry, the platform can read the catalog from a registered broker and use the capability to decide whether to call GET instance. The broker must ensure the endpoint is reachable from the platform, properly authenticates credentials, and returns details corresponding to the instance managed by the platform.

With Kubernetes, the OSB API integration component (service catalog/controller or a custom controller) must support the retrieval capability in order to call this endpoint. Kubernetes does not automatically turn every service broker into an instance query API by default; behavior depends on the installed controller or integration component. The broker must still comply with the OSB API and provide consistent responses.

In multi-replica deployments, all replicas must share consistent persistence or a consistent read model. Do not let replica A serve a catalog with retrieval enabled while replica B lacks the handler or cannot read instance data. Enabling the capability and rolling out the handler should be coordinated in the same release version.

## 15. Checklist Before Advertising instances_retrievable=true

- The `GET /v2/service_instances/{instance_id}` endpoint is implemented according to the supported OSB API version.
- The request reads and verifies `instance_id`, `service_id`, and `plan_id`.
- Service/plan data and parameters are durably persisted from provision/update.
- The response contains only allowed fields and no credentials or internal data.
- The endpoint is a read operation and does not provision, update, or create new operations.
- Not found, mismatch, unauthorized, and dependency failure errors are properly mapped.
- All replicas can access the same record and return consistent results.
- The catalog advertises the capability accurately for implemented services.
- Catalog, happy path, error, security, update, and deprovision tests all pass.
- The target platform has been confirmed to support this retrieval behavior.

`instances_retrievable` is a concrete commitment between the broker and the platform. When advertising `true`, the broker must provide a genuinely useful, consistent, and secure GET service instance implementation. Persisting configuration snapshots alongside service/plan identifiers, validating query parameters, separating public responses from internal data, and deploying consistently across all replicas enable Spring Cloud Service Broker to fulfill this capability throughout the resource lifecycle.
