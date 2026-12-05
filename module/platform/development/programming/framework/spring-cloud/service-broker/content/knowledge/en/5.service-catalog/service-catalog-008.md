# The bindable, instances_retrievable, and bindings_retrievable flags

In the Open Service Broker API (OSB API), the catalog does not merely list service names and plans. Each service definition also advertises the capabilities supported by the broker. The three flags `bindable`, `instances_retrievable`, and `bindings_retrievable` inform the platform whether bindings can be created for the service or whether existing instance and binding details can be retrieved.

These three flags describe service-level capabilities in the catalog. They form a contract between the broker and the platform: when advertising a capability, the broker must implement the corresponding endpoint and maintain sufficient data to perform that behavior. Setting a flag to `true` in the catalog does not create the functionality if the service implementation and persistence layer do not support it.

## 1. Distinguishing the three capabilities

| Flag in catalog | Question the platform needs answered | Advertised behavior | Primary endpoint |
|---|---|---|---|
| `bindable` | Can service instances be bound to consumers? | Allows creating and deleting service bindings | `PUT` and `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` |
| `instances_retrievable` | Can the broker return details of a created instance? | Allows the platform to fetch a service instance | `GET /v2/service_instances/{instance_id}` |
| `bindings_retrievable` | Can the broker return details of a created binding? | Allows the platform to fetch a service binding | `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}` |

The key point to remember is that `bindable` addresses creating and revoking access; `bindings_retrievable` addresses reading back binding details. A service can allow binding without supporting binding retrieval. Likewise, instance retrieval capability is independent of binding capability.

In JSON catalogs, field names use snake_case per the OSB API. In Spring Cloud Open Service Broker Java models, builders use the corresponding camelCase methods such as `bindable`, `instancesRetrievable()`, and `bindingsRetrievable()`.

## 2. bindable: does the service support binding?

`bindable` indicates whether the service can create service bindings for a consumer. A binding is an association between a service instance and an application, route, or other consumer. For example, with PostgreSQL, an instance represents a provisioned database; a binding creates a dedicated database user and returns connection details so an application can access the database.

When `bindable: true`, the platform can invoke:

- `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` to create a binding.
- `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` to revoke a binding.

The broker must handle those requests through its binding service. When creating a binding, the broker typically verifies that the instance is active, authenticates the consumer, creates credentials or access permissions, persists binding state, and returns the required information. When deleting a binding, the broker revokes the exact credentials or permissions that were created.

When `bindable: false`, the service does not advertise binding capability. The platform should not offer bind operations for that service. This does not mean the service cannot be provisioned. For instance, the broker may create a storage bucket or a resource accessed through an external mechanism outside the platform, without requiring per-application bindings.

`bindable` is a capability of the service definition, so the broker must guarantee consistent behavior across the service's plans. If a group of plans has an entirely different consumption model, design the service offerings and capabilities so the catalog never promises an operation that a plan cannot perform.

## 3. instances_retrievable: service instances can be fetched

`instances_retrievable` indicates whether the broker supports reading back information about a service instance through the fetch endpoint.

When `instances_retrievable: true`, the platform can invoke:

```http
GET /v2/service_instances/inst-7f31?service_id=postgresql&plan_id=standard
X-Broker-API-Version: 2.16
```

The broker returns details of the provisioned instance following the OSB response schema, such as `dashboard_url`, `parameters`, `metadata`, or other relevant information managed and allowed to be disclosed by the broker. This endpoint is useful when the platform needs to synchronize or re-verify instance state and metadata.

To advertise this capability, the broker must implement instance retrieval, look up the exact ID, and construct the response from persisted state. Do not rely solely on the provider being available at fetch time; the broker generally needs to persist the service ID, plan ID, provider resource ID, relevant parameters, and instance state in a durable repository.

When `instances_retrievable` is omitted or set to `false`, the platform must not rely on the GET instance endpoint as a service capability. This does not prevent the platform from creating, updating, or deleting instances through their respective operations. Instance fetching is a separate read capability.

## 4. bindings_retrievable: service bindings can be fetched

`bindings_retrievable` indicates whether the broker supports querying details of an already created binding.

When `bindings_retrievable: true`, the platform can invoke:

```http
GET /v2/service_instances/inst-7f31/service_bindings/bind-a902?service_id=postgresql&plan_id=standard
X-Broker-API-Version: 2.16
```

The broker locates the binding belonging to the right instance and returns a response following the OSB schema. For app bindings, the response may contain `credentials`; for other binding types, the response may contain fields such as `syslog_drain_url`, `route_service_url`, `volume_mounts`, or corresponding binding data. The broker returns only fields appropriate for the created binding type.

Binding retrieval requires the broker to store or safely reconstruct the data returned at bind time. If credentials are generated once and then discarded, the broker cannot honestly advertise `bindings_retrievable: true` for a contract that expects binding details to be returned again. Secrets can be stored in a secret manager while keeping a `secret_reference` in the binding record; the fetch endpoint reads the secret via that reference and returns the response over an authenticated connection.

When `bindings_retrievable` is omitted or set to `false`, the platform should not invoke GET binding as a service capability. This does not prevent creating or deleting bindings when `bindable: true`.

Because the fetch binding response may contain credentials, this endpoint must be protected by platform authentication, TLS, authorization, and log controls. The fetch capability does not mean end-user applications are allowed to call the broker endpoint to read credentials of other bindings.

## 5. Independent flags and configuration matrix

The three flags represent three distinct questions. Several common valid combinations include:

| `bindable` | `instances_retrievable` | `bindings_retrievable` | Meaning |
|---|---|---|---|
| `false` | `false` | `false` | Service can be provisioned/deprovisioned but does not support binding or fetching instances/bindings |
| `true` | `false` | `false` | Can bind/unbind, but platform has no instance or binding fetch capability |
| `true` | `true` | `false` | Can bind/unbind and fetch instances; does not support fetching bindings |
| `true` | `true` | `true` | Supports binding, fetching instances, and fetching bindings |
| `false` | `true` | `false` | Service does not support binding, yet the platform can still fetch instances |

`bindings_retrievable: true` generally only makes sense when the service has bindings to query; therefore, combining `bindable: false` with `bindings_retrievable: true` is inconsistent in business semantics and should be avoided. Fetch flags do not substitute for `bindable`, and one flag should not be inferred from another.

An important example is `bindable=true`, `bindings_retrievable=false`: the platform still creates and deletes bindings normally, but must not assume it can GET the binding to retrieve credentials again. If the platform or operational workflows need to fetch credentials after asynchronous binding creation, the broker should consider advertising and implementing `bindings_retrievable=true`.

## 6. Illustrative catalog JSON

The example below advertises PostgreSQL with support for binding and fetching both instances and bindings:

```json
{
  "services": [
    {
      "id": "postgresql",
      "name": "PostgreSQL",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "instances_retrievable": true,
      "bindings_retrievable": true,
      "plans": [
        {
          "id": "standard",
          "name": "standard",
          "description": "Database for standard workloads",
          "free": false
        }
      ]
    }
  ]
}
```

A service that does not require binding might advertise:

```json
{
  "services": [
    {
      "id": "archive-storage",
      "name": "Archive Storage",
      "description": "Managed archive bucket",
      "bindable": false,
      "instances_retrievable": true,
      "bindings_retrievable": false,
      "plans": [
        {
          "id": "cold",
          "name": "cold",
          "description": "Low-cost archive storage",
          "free": false
        }
      ]
    }
  ]
}
```

In JSON catalogs, `bindable` is a required boolean field on the service definition. `instances_retrievable` and `bindings_retrievable` are optional capabilities; the broker should advertise `true` only when the corresponding endpoints and data are truly supported. When a capability is not declared, the platform should not assume that feature is available.

## 7. Declaring capabilities in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker represents service offerings with `ServiceDefinition`. Java property names use camelCase, and when serialized to the OSB catalog they correspond to snake_case field names.

Example declaring the catalog with builders:

```java
@Configuration
public class BrokerCatalogConfiguration {

    @Bean
    Catalog catalog() {
        Plan standard = Plan.builder()
                .id("postgresql-standard")
                .name("standard")
                .description("PostgreSQL for standard workloads")
                .free(false)
                .build();

        ServiceDefinition postgres = ServiceDefinition.builder()
                .id("postgresql")
                .name("PostgreSQL")
                .description("Managed PostgreSQL database")
                .bindable(true)
                .instancesRetrievable(true)
                .bindingsRetrievable(true)
                .plans(standard)
                .build();

        return Catalog.builder()
                .serviceDefinitions(postgres)
                .build();
    }
}
```

If the service does not support binding, declare `.bindable(false)`. If it does not support fetching instances or bindings, do not enable the corresponding retrieval properties. Keep the catalog accurately aligned with the service implementations registered in the application.

### 7.1. Linking capabilities to service interfaces

In Spring Cloud Open Service Broker, service interfaces are responsible for executing the behavior advertised by the catalog:

| Capability | Interface | Typical methods to support |
|---|---|---|
| `bindable` | `ServiceInstanceBindingService` | `createServiceInstanceBinding()`, `deleteServiceInstanceBinding()` |
| `instances_retrievable` | `ServiceInstanceService` | `getServiceInstance()` |
| `bindings_retrievable` | `ServiceInstanceBindingService` | `getServiceInstanceBinding()` |

Example skeleton for a service supporting instance retrieval and binding:

```java
@Service
public class PostgreSqlInstanceService implements ServiceInstanceService {

    private final InstanceRepository instances;

    public PostgreSqlInstanceService(InstanceRepository instances) {
        this.instances = instances;
    }

    @Override
    public Mono<GetServiceInstanceResponse> getServiceInstance(
            GetServiceInstanceRequest request) {
        return instances.findById(request.getServiceInstanceId())
                .map(instance -> GetServiceInstanceResponse.builder()
                        .dashboardUrl(instance.getDashboardUrl())
                        .build())
                .switchIfEmpty(Mono.error(
                        new IllegalArgumentException("Service instance not found")));
    }
}
```

`InstanceRepository`, entities, and response mapping in the example are application-defined components. The code snippet only illustrates the fetch method; a complete class must also implement the other required business methods of `ServiceInstanceService` per the library version. In production implementations, use the proper OSB error types and response fields appropriate for your library version. Never expose internal data or unauthorized secrets in fetch responses.

The binding service must implement `createServiceInstanceBinding()` and `deleteServiceInstanceBinding()` when `bindable=true`. If `bindings_retrievable=true`, the service must also implement `getServiceInstanceBinding()` and retrieve the corresponding binding data. Example processing structure:

```java
@Service
public class PostgreSqlBindingService implements ServiceInstanceBindingService {

    private final BindingRepository bindings;
    private final CredentialStore credentialStore;

    public PostgreSqlBindingService(
            BindingRepository bindings,
            CredentialStore credentialStore) {
        this.bindings = bindings;
        this.credentialStore = credentialStore;
    }

    @Override
    public Mono<GetServiceInstanceBindingResponse> getServiceInstanceBinding(
            GetServiceInstanceBindingRequest request) {
        return bindings.findByInstanceAndBindingId(
                        request.getServiceInstanceId(),
                        request.getBindingId())
                .flatMap(binding -> credentialStore.read(binding.getSecretReference())
                        .map(credentials -> GetServiceInstanceBindingResponse.builder()
                                .credentials(credentials)
                                .build()));
    }
}
```

This is a skeleton illustrating the read flow; a class implementing the interface must also provide the other required methods per the library version. `CredentialStore` and `BindingRepository` are application abstractions, not default APIs provided by OSB.

## 8. Distinguishing fetch endpoints from last_operation

A common misconception is assuming `instances_retrievable` or `bindings_retrievable` also determines whether the platform can poll operations. In reality, fetching a resource and polling an operation are two distinct behaviors.

| Endpoint | Related capability | Purpose |
|---|---|---|
| `GET /v2/service_instances/{instance_id}` | `instances_retrievable` | Read instance information |
| `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | `bindings_retrievable` | Read binding information |
| `GET /v2/service_instances/{instance_id}/last_operation` | Async instance operation | Check whether provision/update/deprovision has completed |
| `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation` | Async binding operation | Check whether bind/unbind has completed |

For example, a broker can advertise `instances_retrievable=false` while still supporting asynchronous provisioning. When returning `202 Accepted`, the broker must still report status through the `last_operation` endpoint per the protocol. Similarly, `bindings_retrievable=false` does not remove the obligation to report status for an asynchronous binding operation.

`last_operation` returns operation state such as `in progress`, `succeeded`, or `failed`. Fetch endpoints return resource details. A successful operation does not imply the platform can fetch the resource if the retrieval capability has not been advertised.

## 9. Lifecycle and data that must be persisted

These three capabilities directly influence the data the broker must maintain:

```mermaid
flowchart TD
    CAT[Catalog service definition]
    B{bindable?}
    I{instances_retrievable?}
    R{bindings_retrievable?}
    PROV[Provision / Deprovision]
    BIND[Create / Delete binding]
    FI[GET service instance]
    FB[GET service binding]
    NO_BIND[Binding not supported]
    NO_FI[Instance fetch not advertised]
    NO_FB[Binding fetch not advertised]
    CAT --> B
    CAT --> I
    CAT --> R
    B -->|true| BIND
    B -->|false| NO_BIND
    I -->|true| FI
    I -->|false| NO_FI
    R -->|true| FB
    R -->|false| NO_FB
```

The broker's repository typically requires the following data:

| Record | Minimum useful data | Supported capability/operation |
|---|---|---|
| Service instance | `service_instance_id`, `service_id`, `plan_id`, provider resource ID, state, persisted parameters | Provision, update, deprovision; fetch when `instances_retrievable=true` |
| Service binding | `binding_id`, `service_instance_id`, consumer, binding type, secret reference, state | Bind/unbind; fetch when `bindings_retrievable=true` |
| Operation | Operation ID, operation type, related resource, state, error description | Polling for asynchronous operations |

Even if the broker does not advertise instance or binding retrieval, it must still persist minimal state to perform updates, deletions, retries, and reconciliation. Do not persist data only when retrieval capabilities are enabled: deprovision and unbind still need to look up provider resource IDs or secret references.

## 10. Changing capabilities and compatibility with existing resources

Capabilities in the catalog may be cached or periodically re-read by the platform. Changing a flag can alter which operations the platform allows users to invoke. Therefore, capability changes must be treated as contract changes:

- Before changing `bindable` from `true` to `false`, determine how existing bindings will be handled and ensure access revocation workflows remain available.
- Before disabling `instances_retrievable`, verify whether the platform or operational tooling still depends on the instance fetch endpoint.
- Before disabling `bindings_retrievable`, ensure no workflow needs to re-fetch credentials or metadata of previously created bindings.
- When enabling a retrieval flag, implement the endpoint, persistence, and access controls before publishing the new catalog.
- When deploying multiple replicas, ensure all replicas serve the same catalog version and access consistent state.

Never delete instance/binding metadata or secrets just because the current catalog has disabled a fetch capability. Existing resources still need to be updated, unbound, or deprovisioned across the OSB lifecycle.

## 11. Common configuration mistakes

| Misconfiguration or wrong implementation | Consequence | Fix |
|---|---|---|
| `bindable=true` without a working binding service | Platform displays bind functionality but requests fail | Implement create/delete binding and test end-to-end before enabling the flag |
| `bindable=false` while docs or UI instruct to bind | Platform and broker have contradictory contracts | Synchronize catalog, documentation, and actual behavior |
| `instances_retrievable=true` without persisting instance data | GET cannot return stable results after restart | Persist instance metadata and provider references durably |
| `bindings_retrievable=true` when credentials were discarded | Fetch binding cannot return issued data | Store a secret reference or safe reconstruction mechanism |
| Confusing `bindings_retrievable` with `bindable` | Disabling binding fetch breaks binding or vice versa | Configure and test each capability independently |
| Confusing retrieval flags with async polling | Broker omits `last_operation` when returning 202 | Implement operation polling independently of fetch capabilities |
| Returning credentials for a binding ID not belonging to the path's instance | Risk of cross-tenant/cross-resource access | Look up by both instance ID and binding ID, and check authorization |
| Disabling capability and deleting old resource data | Update/delete/retry cannot complete | Retain necessary data until resources are deprovisioned |

## 12. Checklist before publishing the catalog

- [ ] `bindable` accurately reflects whether the service supports creating/deleting bindings.
- [ ] If `instances_retrievable=true`, the GET instance endpoint is implemented with durable data.
- [ ] If `bindings_retrievable=true`, the GET binding endpoint is implemented and returns binding info securely.
- [ ] `bindings_retrievable` is never inferred from `bindable` or vice versa.
- [ ] `last_operation` endpoints work for async operations independently of fetch flags.
- [ ] GET binding checks both `instance_id` and `binding_id`.
- [ ] Credentials are protected and stored using a secret store or appropriate encryption.
- [ ] The catalog is tested alongside controller/service implementations and platform clients.
- [ ] Capability change procedures account for existing instances and bindings.

## 13. References

- [Open Service Broker API Specification — Service object and catalog](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md)
- [Open Service Broker API — Repository](https://github.com/cloudfoundry/servicebroker)
- [Spring Cloud Open Service Broker — Reference Guide](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/)
- [Spring Cloud Open Service Broker — API documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/)

Field names in the catalog follow the OSB API standard: `bindable`, `instances_retrievable`, and `bindings_retrievable`. The Java examples illustrate declaring the corresponding properties in `ServiceDefinition`; when implementing, cross-check against the exact Spring Cloud Open Service Broker version used in your project.
