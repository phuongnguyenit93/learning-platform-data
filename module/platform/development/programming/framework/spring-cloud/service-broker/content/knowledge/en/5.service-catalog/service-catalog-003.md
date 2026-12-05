# Publishing a catalog via GET /v2/catalog

## 1. Role of the catalog in a service broker

The catalog is the description of the services that a service broker can provide to a platform. Before users request resource creation, the platform needs to know what types of services the broker has, what plans each service offers, and which lifecycle capabilities are supported. The Open Service Broker API (OSB API) standardizes this exchange through the `GET /v2/catalog` endpoint.

In the `SPRING_CLOUD_SERVICE_BROKER` module, Spring Cloud Open Service Broker provides the infrastructure to build an OSB API-compliant broker. The application defines the catalog and the business rules for each service. When the platform calls `GET /v2/catalog`, the broker returns the list of service definitions along with the plans published by the broker.

The catalog answers the question of **what the broker can provide**. It is not a list of running instances, it does not create resources, and it does not issue credentials to applications. Those tasks belong to service instance and service binding operations at other endpoints.

```mermaid
flowchart LR
    Platform[Deployment Platform]
    Request[GET /v2/catalog]
    Broker[Service Broker]
    Catalog[Catalog]
    Services[Service definitions]
    Plans[Service plans]
    Platform --> Request --> Broker --> Catalog
    Catalog --> Services
    Services --> Plans
    Catalog --> Platform
```

The platform can use the catalog to display choices to users, allow administrators to enable offered plans, and determine which operations can be performed on a service. Therefore, the catalog is part of the operational contract between the broker and the platform, not merely descriptive data for UI display.

## 2. Calling the GET /v2/catalog endpoint

The catalog endpoint uses HTTP `GET` and takes no request body. The path is relative to the broker base URL.

```http
GET /v2/catalog HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Accept: application/json
```

Key elements to note:

- `GET` is a read operation for the catalog and does not create or modify service instances.
- `Authorization` carries the broker client credentials according to the platform's configuration; the broker must authenticate the request before returning data.
- `X-Broker-API-Version` indicates the OSB API version used by the client. The broker must verify this version and handle unsupported versions per the contract, typically with HTTP `412 Precondition Failed`.
- `Accept: application/json` specifies the response format expected by the client.

Example call with curl:

```bash
curl --user "$BROKER_USERNAME:$BROKER_PASSWORD" \
  --header "X-Broker-API-Version: 2.17" \
  --header "Accept: application/json" \
  https://broker.example.com/v2/catalog
```

Credentials in the example are taken from environment variables to avoid hardcoding them into commands or source code. In production, use a secret store and appropriate access-granting mechanisms; do not log passwords in pipeline logs.

A successful response has a top-level structure consisting of a JSON object containing a `services` array:

```json
{
  "services": [
    {
      "id": "managed-postgresql",
      "name": "Managed PostgreSQL",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plans": [
        {
          "id": "starter",
          "name": "Starter",
          "description": "Trial plan for small applications",
          "free": true
        }
      ]
    }
  ]
}
```

The example omits optional fields to clarify the structure. In a real response, the broker may publish metadata, tags, additional requirements, parameter schemas, and capability flags. If the broker does not yet provide any services, `services` is still an empty array; the response should not omit this field.

## 3. Service definition: describing a type of service

Each element in `services` is a service definition. It describes a type of service managed by the broker, such as PostgreSQL, Redis, object storage, a message queue, or an internal service.

Important fields include:

| Field | Meaning |
|---|---|
| `id` | Unique and stable identifier of the service within the broker. The platform uses this ID in provisioning, update, and deprovisioning requests. |
| `name` | Service name displayed to users or administrators. |
| `description` | Description of the service's purpose and characteristics. |
| `bindable` | Indicates whether service instances support binding. |
| `plans` | List of plans offered by the service. |
| `tags` | Classification labels for the platform to search or display the service. |
| `requires` | Capabilities or integration types that the service requires from the platform. |
| `metadata` | Supplementary information for display or integration. |
| `dashboard_client` | Client information for dashboard/SSO integration when supported by the broker. |

`id` must be stable. For instance, if a service has ID `managed-postgresql`, instances created under this ID will continue referencing it throughout their lifecycle. Changing the ID to `postgres-service` after instances already exist can prevent the broker from recognizing old delete or update requests. If you want to change the display name, you can change `name` while keeping the ID unchanged.

`bindable` is a service-level flag. When `true`, the broker allows creating bindings for instances of that service and must be able to handle service binding endpoints. When `false`, the platform should not offer binding operations for the service. Do not set `bindable: true` just so the UI shows a connect button when the broker cannot issue and revoke credentials yet.

### 3.1. Tags, requires, and metadata

`tags` is a list of strings helping the platform categorize the service. For example:

```json
"tags": ["database", "relational", "postgresql"]
```

Tags should be concise, meaningful, and consistent across services. They aid search or display but do not replace `id` and do not govern access permissions.

`requires` describes platform capabilities needed to use the service. Values defined by the OSB API for certain integrations may include `syslog_drain`, `route_forwarding`, and `volume_mount`. The broker should publish only requirements the service genuinely needs. The platform may rely on this field to determine whether the service fits the deployment environment.

`metadata` is an extensible object. Common keys for display information include `displayName`, `imageUrl`, `longDescription`, `providerDisplayName`, `documentationUrl`, or `supportUrl`. This is metadata, not an authoritative source for business logic. Never put passwords, tokens, instance-specific connection details, or personal data into catalog metadata.

`dashboard_client` can describe integration details between the platform and the broker's dashboard, such as client ID, secret, and redirect URI per the contract. Publish this only when the broker actually supports the corresponding dashboard flow; manage sensitive values according to security policies and never log them.

## 4. Service plan: options within a service

A service definition typically has multiple plans. A plan describes a specific resource tier or configuration that consumers can select, such as storage capacity, maximum connections, performance tier, data retention period, or backup features.

Common fields of a plan:

| Field | Meaning |
|---|---|
| `id` | Stable identifier of the plan within the service. |
| `name` | Displayed plan name. |
| `description` | Description of the plan's resources and limits. |
| `free` | Indicates whether the plan is free, if declared. |
| `metadata` | Additional display details such as specs, costs, or labels. |
| `schemas` | JSON Schema describing valid parameters for supported operations. |

Plan IDs are typically understood within the service scope. For example, the `managed-postgresql` service might have `starter`, `standard`, and `high-availability`. The broker must retain the ability to recognize IDs already used by existing instances, even if a plan stops being offered for new instances.

Example of three plans with different characteristics:

| Plan | Illustrative resources | Purpose |
|---|---|---|
| `starter` | 1 vCPU, 1 GB RAM, 10 GB storage | Testing and small applications. |
| `standard` | 2 vCPU, 4 GB RAM, 100 GB storage | Medium-scale production applications. |
| `high-availability` | 4 vCPU, 8 GB RAM, 250 GB storage, replicas | Applications requiring high availability. |

The specifications in the table are design examples only. The broker must ensure the plan description matches the actual configuration created by the infrastructure adapter. If the description states 100 GB but provisioning allocates only 50 GB, the platform and users will make decisions based on inaccurate information.

`free` only indicates whether a plan is free in the catalog sense. It does not replace the platform's billing or quota policies. A plan may be free in an environment while still subject to instance count or resource quotas.

### 4.1. Plan parameter schemas

The `schemas` field lets the broker describe the structure of `parameters` accepted in operations. The platform can use schemas to help generate configuration forms and validate input before sending requests. The broker must still validate on the server side because clients may bypass or interpret schemas differently.

Common schema branches include:

- `service_instance.create.parameters`: parameters when provisioning an instance.
- `service_instance.update.parameters`: parameters when updating an instance.
- `service_binding.create.parameters`: parameters when creating a binding.

Condensed schema example:

```json
{
  "schemas": {
    "service_instance": {
      "create": {
        "parameters": {
          "type": "object",
          "properties": {
            "database_name": {
              "type": "string",
              "minLength": 1,
              "maxLength": 48
            },
            "backup_enabled": {
              "type": "boolean",
              "default": true
            }
          },
          "required": ["database_name"],
          "additionalProperties": false
        }
      },
      "update": {
        "parameters": {
          "type": "object",
          "properties": {
            "storage_gb": {
              "type": "integer",
              "minimum": 10,
              "maximum": 500
            }
          },
          "additionalProperties": false
        }
      }
    },
    "service_binding": {
      "create": {
        "parameters": {
          "type": "object",
          "properties": {
            "access_role": {
              "type": "string",
              "enum": ["read-only", "read-write"]
            }
          }
        }
      }
    }
  }
}
```

Schemas must accurately reflect the parameters accepted by the implementation. Do not advertise a `storage_gb` property if the adapter cannot apply that change. When changing schemas, consider backward compatibility with applications and tools that have saved older configurations.

## 5. Service-level capability flags

The catalog does not only describe names and plans. Capability flags tell the platform whether the broker supports certain lifecycle operations.

| Flag | Meaning and consequence |
|---|---|
| `bindable` | Instances can be bound. If `true`, the broker must implement issuing and revoking bindings per the contract. |
| `plan_updateable` | Instances can be switched to another plan via update operations within the broker's constraints. |
| `instances_retrievable` | The broker supports reading back instance details via the retrieve endpoint. |
| `bindings_retrievable` | The broker supports reading back binding details via the retrieve endpoint. |
| `allow_context_updates` | The broker supports updating instance context via the API update mechanism. |

Optional flags should be set deliberately and match the OSB API version supported by the broker. If a flag is omitted, clients may interpret it using the default value specified by that API version. When a capability needs to be disabled, express it according to the specification's rules rather than relying on how a particular platform happens to treat a missing field.

`plan_updateable` is a service-level capability; it does not mean every pair of plans can be transitioned. The broker must still validate the target plan, instance state, resource limits, and specific transition eligibility when receiving an update request. Similarly, `bindable: true` does not mean every consumer is authorized; the business layer must still validate permissions and binding parameters.

## 6. Designing the catalog in alignment with the service lifecycle

The catalog is usually read by the platform when registering the broker or refreshing the service list. Some platforms cache it and administrators may need a refresh action to see changes. Therefore, the broker should design a stable catalog and follow a controlled change strategy.

### 6.1. Preserving ID stability and plan compatibility

`service.id` and `plan.id` are persisted in instances created by the platform. When changing names or descriptions, display fields may be updated while IDs should remain unchanged. If a plan needs to be discontinued, you must decide how to keep handling existing instances: the broker still needs to understand the old plan during update or deprovision if the API requires those IDs.

Do not reuse an old plan's ID for a configuration with a different meaning. If `standard` previously had 100 GB of storage and is later changed to 500 GB, instances provisioned under the old definition could be misinterpreted during deprovisioning or status checks. Creating a new plan ID is usually safer when meaning and resource characteristics change incompatibly.

### 6.2. Catalog and implementation must stay consistent

Every published detail must have a corresponding execution path:

- `bindable: true` must be paired with the ability to create and delete bindings.
- `plan_updateable: true` must be paired with update logic and plan transition checks.
- `instances_retrievable: true` must be paired with the retrieve instance endpoint.
- `bindings_retrievable: true` must be paired with the retrieve binding endpoint.
- Parameter schemas must match validation and the adapter.
- `requires` must match the platform capabilities required to run the service.

If the catalog promises a feature that the broker does not implement, the platform may show an unusable option or send requests that fail. Conversely, failing to advertise a capability the broker already supports can prevent the platform from utilizing that feature.

### 6.3. Separating the catalog from instance state

The catalog is a product-level description: which services and plans can be chosen. Instance state is resource-level data: which instances are currently provisioning, active, updating, or deprovisioning. Do not place information such as passwords, instance-specific hostnames, or consumer lists into the catalog. Such details belong in binding responses or protected retrieve endpoints.

If the catalog is dynamically generated from a configuration database, avoid letting GET requests mutate business state. Reading the catalog should be safe, repeatable, and must not trigger provisioning. If the catalog depends on configuration from multiple sources, validate and normalize the data before publishing to avoid returning a partial catalog or inconsistent IDs.

## 7. Providing the catalog with Spring Cloud Open Service Broker

In a Spring Boot application, Spring Cloud Open Service Broker provides web components that handle the OSB API and invoke service interfaces supplied by the application. For the catalog, the application implements `CatalogService`. The framework uses this bean to serve `GET /v2/catalog`; normally there is no need to write another controller for the same endpoint.

Example illustrating a static catalog:

```java
@Service
public class ExampleCatalogService implements CatalogService {

    @Override
    public Mono<Catalog> getCatalog() {
        Plan starter = Plan.builder()
                .id("starter")
                .name("Starter")
                .description("Trial plan")
                .free(true)
                .build();

        ServiceDefinition postgres = ServiceDefinition.builder()
                .id("managed-postgresql")
                .name("Managed PostgreSQL")
                .description("Managed PostgreSQL database")
                .bindable(true)
                .plans(List.of(starter))
                .build();

        return Mono.just(Catalog.builder()
                .serviceDefinitions(List.of(postgres))
                .build());
    }
}
```

This is a condensed example; exact imports and signatures must match the Spring Cloud Open Service Broker version in your application's dependencies. Common model classes used to describe the catalog include `Catalog`, `ServiceDefinition`, and `Plan`. When the catalog is stored in a database or configuration files, the implementation can read data from a repository and map it to the corresponding models.

For a dynamic catalog, separate the data source and mapping process from the service interface:

```mermaid
flowchart LR
    Controller[OSB Catalog endpoint]
    CatalogService[CatalogService implementation]
    Repository[Catalog repository]
    Mapper[Catalog mapper]
    Model[Catalog response model]
    Controller --> CatalogService
    CatalogService --> Repository
    Repository --> Mapper
    Mapper --> Model
    Model --> Controller
```

The repository manages configured service/plan data; the mapper converts internal data into OSB API models. This organization makes it possible to change how the catalog is stored without forcing changes to the controller or HTTP contract. Validate the catalog at startup or before publishing new configurations to catch duplicate IDs, plans missing required fields, and invalid schemas.

Do not create multiple `CatalogService` beans competing for the same broker without a clear routing mechanism. If the broker provides multiple service groups, aggregate them into a single catalog service or use a unified repository/registry to return all service definitions.

## 8. Testing the catalog endpoint

Catalog testing must verify both the protocol structure and the business meaning of the data.

| Case | What to verify |
|---|---|
| Successful catalog read | Success HTTP status, JSON contains `services`, and all service definitions are valid. |
| Empty catalog | Returns `services: []`, does not return malformed body or out-of-contract null. |
| Missing authentication | Request is rejected according to security policy. |
| Invalid credentials | Does not disclose catalog contents to unauthorized clients. |
| Unsupported API version | Returns an appropriate version error, typically `412 Precondition Failed`. |
| Duplicate service IDs | Validation catches invalid catalog configuration before publishing. |
| Plan assigned to wrong service | Catalog does not contain incorrect service-plan relationships. |
| Incorrect capability flags | Bindable/updateable/retrievable flags match actual endpoints. |
| Incorrect parameter schemas | The platform receives schemas matching the parameters the broker actually accepts. |
| Catalog changes | Old IDs still work for existing instances; new changes are published in a controlled manner. |

Example API-level check:

```bash
curl --silent --show-error \
  --user "$BROKER_USERNAME:$BROKER_PASSWORD" \
  --header "X-Broker-API-Version: 2.17" \
  --header "Accept: application/json" \
  --write-out "HTTP %{http_code}\n" \
  https://broker.example.com/v2/catalog
```

In automated tests, you can call `CatalogService` directly to verify model data, alongside integration tests to verify that the endpoint is properly registered by the framework, version headers are handled, and the JSON response has the right structure. These two testing layers complement each other: service tests do not prove the HTTP route works, while standalone HTTP tests might miss business-level catalog mistakes.

## 9. Common design mistakes

- **IDs changing with display names:** renaming a service causes its ID to change, making old instances hard to recognize. Use stable IDs separated from display names.
- **Over-advertising capabilities:** setting `bindable` or `plan_updateable` to `true` even though the corresponding endpoints are not implemented. The catalog must reflect real capabilities.
- **Plan descriptions not matching resources:** users choose a plan based on specs, but the adapter provisions a different configuration. Use a single unified configuration source for both descriptions and provisioning.
- **Schemas not validated on the server:** relying solely on the platform UI to validate parameters. The broker must still validate every request on the backend.
- **Putting secrets into metadata:** the catalog may be read by platform management components. Publish only descriptive information, never instance credentials.
- **Catalog depending on local state:** one replica returns a different catalog from another. Replicas must share the same configuration source or catalog version.
- **Deleting a plan currently in use:** the broker can no longer recognize the old plan ID when handling existing instances. Maintain compatibility for old resource lifecycles.

## 10. Key principles to remember

1. `GET /v2/catalog` is the read endpoint for the platform to discover service definitions and plans.
2. The response has a root object containing the `services` array; each service contains its plans.
3. `service.id` and `plan.id` must be stable so subsequent lifecycle operations reference them accurately.
4. `bindable`, `plan_updateable`, `instances_retrievable`, and `bindings_retrievable` are commitments regarding the broker's capabilities.
5. Tags, requires, metadata, and schemas help the platform understand categorization, integration requirements, display information, and valid parameters.
6. The catalog does not contain instance-specific state or credentials.
7. In Spring Cloud Open Service Broker, provide the catalog via `CatalogService` and let the framework map that service to the OSB endpoint.
8. Verify the HTTP response, model structure, ID stability, and consistency between the catalog and the implementation.

When the catalog accurately describes services, plans, and actual capabilities, the platform can present the right choices to users and send appropriate lifecycle requests. This is the first step for a Spring Cloud service broker to provide services consistently and remain operable over the long term.
