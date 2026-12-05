# Catalog, ServiceDefinition, and Plan Structure

A service broker following the Open Service Broker API (OSB API) needs to publish a catalog so that platforms such as Cloud Foundry or Kubernetes know which services the broker provides and which configurations users can choose from. This catalog is called a *service catalog*. In Spring Cloud Open Service Broker, the catalog is represented by models such as `Catalog`, `ServiceDefinition`, and `Plan`, and is then provided to the protocol layer through a `CatalogService` bean.

These three concepts have a hierarchical relationship. `Catalog` is the collection of services that the broker publishes. Each `ServiceDefinition` describes a type of service, such as PostgreSQL or Redis. Each service definition contains one or more `Plan` objects, describing the provisioning variants of that service such as capacity, performance, features, region, or service tier. The platform reads this structure to display choices; when a user selects a plan and requests to create an instance, the broker uses the corresponding identifiers to execute the business logic.

## 1. Role of the service catalog in broker architecture

The catalog is the service publication contract between the broker and the platform. It answers three questions: what services the broker has, what plans each service has, and which capabilities are supported. The catalog is not where resource allocation takes place. It describes what the broker can provide so the platform can make appropriate selections.

General flow:

```mermaid
flowchart TD
    P[OSB Platform] -->|GET /v2/catalog| E[Broker Catalog Endpoint]
    E --> F[Spring Cloud Open Service Broker]
    F -->|Calls CatalogService| C[Catalog]
    C --> S1[ServiceDefinition: PostgreSQL]
    C --> S2[ServiceDefinition: Redis]
    S1 --> P1[Plan: small]
    S1 --> P2[Plan: production]
    S2 --> P3[Plan: cache-small]
    P -->|Provision with service_id and plan_id| B[Broker Business Logic]
    B --> R[Create Corresponding Resources]
```

The platform typically queries the catalog endpoint, reads the list of services and plans, and then lets the user select a pair of identifiers. In a provision request, the platform sends `service_id` and `plan_id` along with `instance_id`, parameters, and relevant context. The broker must look up these identifiers in the corresponding catalog configuration or registry, validate policies, and only then provision.

Because the catalog directly affects user choices and subsequent lifecycle requests, the published data must be stable, consistent with the broker's actual capabilities, and compatible across releases.

## 2. Hierarchical structure of Catalog, ServiceDefinition, and Plan

### 2.1 Catalog: collection of published services

`Catalog` is the top-level object containing the list of service definitions. A broker can publish a single service or multiple independent services. For example, a data infrastructure management broker can publish PostgreSQL, Redis, and object storage in the same catalog.

At the protocol level, the platform reads this list through the OSB API catalog endpoint, typically `GET /v2/catalog`. Spring Cloud Open Service Broker provides the `Catalog` model and the endpoint integration mechanism; the broker application supplies the catalog bean via `CatalogService`.

The catalog should be treated as a controlled public configuration. If the service list is generated from a database or external configuration, the broker still needs to validate the data before returning it. Do not include credentials, tokens, sensitive internal addresses, or private tenant information in the catalog because this content may be cached by the platform and displayed to users.

### 2.2 ServiceDefinition: a type of service

`ServiceDefinition` describes a service offering provided by the broker. For example, `managed-postgresql` is a PostgreSQL database service type managed by the broker. A service definition includes the following key fields:

- `id`: unique, stable identifier of the service within the broker. This is the key the platform sends back in lifecycle operations.
- `name`: short name for the platform and users to identify the service.
- `description`: description of the service's content and purpose.
- `bindable`: indicates whether the service supports creating bindings.
- `plans`: list of plans provided by the service.
- `tags`: keywords for categorization or search support.
- `requires`: special features or capabilities the service requires from the platform, if any.
- `metadata`: additional information for display or UI integration.
- Capability flags such as `instances_retrievable`, `bindings_retrievable`, and `plan_updateable` describe the operations supported by the broker under the OSB API contract.

Not all fields have the same requirement level across all OSB API versions or library models. When implementing, check the API version and the Spring Cloud Open Service Broker version in use. Capability flag fields must reflect implemented behavior, not intended goals.

### 2.3 Plan: a provisioning configuration of a service

`Plan` describes a specific variant of a service. For PostgreSQL, the broker may publish a `small` plan for testing environments and a `production` plan for systems requiring higher capacity, performance, and availability. For Redis, plans may differ in memory, persistence policy, or topology.

Common plan attributes include:

- `id`: stable identifier of the plan, sent back by the platform during provision or update.
- `name`: short name of the plan.
- `description`: description of the plan's characteristics and limits.
- `free`: indicates whether the plan is free according to the API contract and version used.
- `bindable`: binding capability information at the plan level if the API/model version supports this field; must be consistent with the service's capability.
- `schemas`: schemas describing allowed input parameters when creating or updating an instance, and when creating a binding if supported.
- `metadata`: additional information for the UI or platform.
- `maintenance_info`: maintenance version information if the broker uses the API's maintenance mechanism.

A plan must describe a configuration that the broker can actually provision. For example, the `small` plan may map to a configuration limiting CPU, RAM, and storage capacity; the `production` plan may map to a configuration with backups and replicas. The concrete meaning of each plan must be stored in a registry or business configuration so that the provisioner uses the same definition.

## 3. Catalog example following the OSB API structure

The example below illustrates a broker publishing a PostgreSQL service with two plans. The IDs are illustrative values; a real system needs to generate and maintain stable identifiers.

```json
{
  "services": [
    {
      "id": "7f2f4c70-3e1a-4e9b-9b5e-2b6e2e0a1001",
      "name": "managed-postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "instances_retrievable": true,
      "bindings_retrievable": false,
      "plan_updateable": true,
      "plans": [
        {
          "id": "7f2f4c70-3e1a-4e9b-9b5e-2b6e2e0a2001",
          "name": "small",
          "description": "For testing and small workloads",
          "free": false,
          "metadata": {
            "displayName": "Small"
          }
        },
        {
          "id": "7f2f4c70-3e1a-4e9b-9b5e-2b6e2e0a2002",
          "name": "production",
          "description": "For production applications",
          "free": false,
          "metadata": {
            "displayName": "Production"
          }
        }
      ],
      "tags": ["database", "postgresql", "sql"],
      "requires": [],
      "metadata": {
        "displayName": "Managed PostgreSQL",
        "providerDisplayName": "Example Platform",
        "documentationUrl": "https://example.invalid/docs/postgresql"
      }
    }
  ]
}
```

In the example, the service supports binding so `bindable` is set to `true`. The broker also publishes instance retrieval capability and plan update capability. These values are valid only if the corresponding handlers are actually implemented and satisfy the API contract. If the broker does not support binding retrieval, `bindings_retrievable` is set to `false`.

`metadata` helps the platform present friendlier information, such as display name or documentation URL. Attributes in metadata often depend on platform conventions; metadata should not be used to replace protocol fields with standard semantics such as `id`, `bindable`, or `plan_updateable`.

## 4. Registering CatalogService in Spring Cloud Open Service Broker

In a Spring application, `CatalogService` is the extension point that supplies the catalog to the framework. An implementation is typically registered as a bean with `@Service` or declared via `@Bean` in a `@Configuration` class.

Illustrative example using the library model builders:

```java
package com.example.broker.catalog;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.cloud.servicebroker.model.catalog.Catalog;
import org.springframework.cloud.servicebroker.model.catalog.Plan;
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;
import org.springframework.cloud.servicebroker.service.CatalogService;

@Service
public class BrokerCatalogService implements CatalogService {

    @Override
    public Catalog getCatalog() {
        Plan small = Plan.builder()
                .id("7f2f4c70-3e1a-4e9b-9b5e-2b6e2e0a2001")
                .name("small")
                .description("For testing and small workloads")
                .free(false)
                .build();

        Plan production = Plan.builder()
                .id("7f2f4c70-3e1a-4e9b-9b5e-2b6e2e0a2002")
                .name("production")
                .description("For production applications")
                .free(false)
                .build();

        ServiceDefinition postgresql = ServiceDefinition.builder()
                .id("7f2f4c70-3e1a-4e9b-9b5e-2b6e2e0a1001")
                .name("managed-postgresql")
                .description("Managed PostgreSQL database")
                .bindable(true)
                .planUpdateable(true)
                .instancesRetrievable(true)
                .bindingsRetrievable(false)
                .plans(List.of(small, production))
                .tags(List.of("database", "postgresql", "sql"))
                .build();

        return Catalog.builder()
                .serviceDefinitions(List.of(postgresql))
                .build();
    }
}
```

Package names, model types, and some builder methods may change depending on the library version. Verify against your actual dependencies before using the example code verbatim. In particular, if the version you are using has a reactive API or changed method names, the implementation must follow the exact interfaces and models of that version. The goal of the example is to show how a `CatalogService` bean constructs a `Catalog` containing service definitions and plans.

If the catalog is loaded from configuration, you can separate the model construction into a `CatalogFactory` or `CatalogRegistry`. Then `CatalogService` simply calls the factory to retrieve the validated catalog. This separation avoids mixing catalog data with the framework adapter layer and enables testing the catalog without starting an HTTP server.

## 5. Mapping a Plan to actual provisioning policies

A plan is only useful when the broker understands and enforces its meaning accurately. You should not merely check that `plan_id` is present in the request and forward the raw request to the provider. The broker needs a registry that maps plan identifiers to resource policies.

Example:

| Plan ID | Plan name | Illustrative business configuration |
|---|---|---|
| `...2001` | `small` | 1 vCPU, 2 GB RAM, 20 GB storage, daily backups |
| `...2002` | `production` | 4 vCPU, 16 GB RAM, 200 GB storage, backups and replicas |

In the application, the registry can represent that configuration with a domain type:

```java
public record DatabasePlan(
        String id,
        String name,
        int vcpu,
        int memoryGb,
        int storageGb,
        boolean backupEnabled,
        int replicaCount) {
}
```

The provision use case receives `plan_id`, looks up the plan in the registry, verifies that the plan is still permitted for provisioning, and uses the validated configuration to call the provider adapter. Avoid trusting resource specifications sent by the client if those specifications are supposed to be controlled by the plan. If users are allowed to pass custom parameters, the broker must validate them against the schema and the plan's limits.

When updating an instance, the broker must check whether the service declares `plan_updateable` and whether the target plan is allowed to transition from the current plan. This flag represents plan update capability at the service level; it does not mean every pair of plans can be transitioned or that every change happens without downtime. The transition policy remains the responsibility of the broker.

## 6. Meaning of ServiceDefinition capability flags

Capability flags in a service definition affect how the platform interacts with the broker. Their meanings must be clearly understood before enabling them:

| Field | Protocol-level meaning | Required responsibility in the broker |
|---|---|---|
| `bindable` | Whether the service supports creating bindings | Implement bind/unbind and manage credentials and access permissions |
| `instances_retrievable` | The platform can request retrieval of service instance information | Provide a retrieval handler with appropriate data |
| `bindings_retrievable` | The platform can request retrieval of binding information | Provide a binding retrieval handler if this capability is advertised |
| `plan_updateable` | The service allows requests to change the plan | Implement validation and execution of plan transitions |
| `requires` | Platform capabilities required by the service | Declare only requirements that the target platform can satisfy |

A misconfigured flag can cause the platform to invoke an operation the broker does not yet support or fail to provide functionality users expect. Therefore, the catalog must be tested alongside actual handlers. For a non-bindable service, set `bindable` to `false` and do not advertise a hypothetical binding flow.

The `requires` field is typically used to declare special capabilities the platform must provide, such as log integration or volume-related capabilities, depending on the OSB API version. Do not add values simply because the broker uses an internal technology; declare them only when they are part of the contract between the broker and the platform.

## 7. Parameter schemas for each Plan

A plan can publish schemas so the platform knows which parameters are accepted when creating or updating a service instance, or when creating a binding. Schemas help the platform UI generate appropriate forms and help users understand the expected input data.

Example instance creation schema for a PostgreSQL service:

```json
{
  "service_instance": {
    "create": {
      "parameters": {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "type": "object",
        "properties": {
          "database_name": {
            "type": "string",
            "pattern": "^[a-zA-Z][a-zA-Z0-9_]{0,62}$"
          },
          "region": {
            "type": "string",
            "enum": ["ap-southeast-1", "ap-southeast-2"]
          }
        },
        "required": ["database_name"],
        "additionalProperties": false
      }
    }
  }
}
```

Schemas must align with the platform's capabilities and the OSB API version. The broker must still validate requests on the server side; you cannot treat the platform's rendering of a form from the schema as proof that the input data is safe. Validate types, limits, permissions, tenant, and plan policies before calling the provider.

Do not put secret parameters such as user-supplied passwords into display metadata. If a sensitive parameter is genuinely necessary, you must consider how it is transmitted, stored, masked in logs, and deleted according to security policy.

## 8. Identifier rules and catalog stability

`service_id` and `plan_id` are the protocol keys that the platform uses in subsequent requests. Therefore, they need to remain stable across releases. You can use UUIDs or string identifiers managed as constants; the key is not generating new random IDs on every application startup.

Several principles should be followed:

1. Each service has a unique ID within the broker scope, and each plan has a unique ID within the broker scope as required by the OSB API.
2. Do not use display names as keys instead of IDs. Names can be improved for readability, while IDs already stored by the platform must be preserved.
3. Do not reuse an old ID for a service or plan with a different meaning. Doing so can cause existing instances to be misinterpreted.
4. When discontinuing a plan, you need a strategy for existing instances: continue supporting update/deprovision, mark the plan as closed for new provisioning, or migrate in a controlled manner.
5. Changes to schemas or plan limits should be treated as contract changes; you must evaluate their impact on users and integrated platforms.

For example, if the `small` plan's configuration changes from 2 GB to 4 GB, the broker must decide whether the change applies only to new instances or also to existing ones. If the plan's ID is changed, the platform may fail to recognize the plan that older instances are using. The catalog should therefore be managed as part of the public API.

## 9. Metadata, tags, and discoverability

`tags` help the platform or search UI categorize services. For PostgreSQL, tags such as `database`, `sql`, and `postgresql` can help users find the right service type. Only use tags that accurately describe the service's nature; do not use tags to pass authorization policies.

`metadata` provides supplementary information such as display name, image, long description, provider, or documentation URL. How platforms use individual metadata properties may vary. The broker should keep metadata concise, accurate, free of secrets, and not dependent on every platform understanding the same custom extension keys.

`schemas` can help the platform build parameter forms. `bullets` or `costs` may be used by some API versions or UIs to present plan benefits and pricing. Only publish costs when the data has clear meaning and matches the actual billing model. Do not let marketing descriptions contradict the resource limits or SLAs enforced by the broker.

## 10. Static catalogs and configuration-driven catalogs

For small brokers, the catalog can be declared statically in Java using builders or configuration files. This approach is simple, easy to verify, and suitable when the catalog changes alongside application releases.

For larger brokers, service and plan definitions can be stored in versioned configuration or a dedicated registry. In that case, pay attention to:

- Validating registry data upon loading, including duplicate IDs, missing required fields, plans not belonging to a service, and malformed metadata.
- Having an appropriate caching policy if the catalog is queried frequently.
- Ensuring previously created instances can still look up old plans to handle update or deprovision operations.
- Defining when a new catalog takes effect and how multiple broker replicas synchronize configuration.
- Avoiding partial registry updates that cause different replicas to return different catalogs during the same window.

If the catalog is loaded from a database at startup, you can validate it and keep an immutable snapshot in memory. If the catalog changes dynamically, you need a synchronized update and versioning mechanism. Avoid querying an unstable configuration source on every catalog request without timeouts or caching.

The catalog generally describes the services the broker offers broadly, rather than listing private resources per tenant. Whether a user is authorized to provision a plan should be checked in the provision business logic based on trusted identity and policies.

## 11. Testing the catalog and consistency with handlers

The catalog should be tested both independently and through the endpoint. Several test cases should be included:

- The catalog contains at least one service when the broker is expected to publish services.
- Service IDs and plan IDs are non-empty, unique, and stable.
- Each service has valid plans, sufficiently clear descriptions, and no duplicate plan IDs.
- `bindable`, `plan_updateable`, `instances_retrievable`, and `bindings_retrievable` match the registered handlers.
- Parameter schemas accept inputs permitted by the use case and reject inputs outside the limits.
- Each published plan maps to an executable provisioning configuration.
- The catalog returned through the OSB API endpoint has the correct structure and does not expose sensitive information.

Example unit test for the catalog service (package names and builders depend on the library version):

```java
class BrokerCatalogServiceTest {

    private final BrokerCatalogService catalogService =
            new BrokerCatalogService();

    @Test
    void exposesStableServiceAndPlanIds() {
        Catalog catalog = catalogService.getCatalog();

        assertThat(catalog.getServiceDefinitions()).hasSize(1);

        ServiceDefinition service = catalog.getServiceDefinitions().get(0);
        assertThat(service.getId()).isEqualTo("7f2f4c70-3e1a-4e9b-9b5e-2b6e2e0a1001");
        assertThat(service.getPlans()).extracting(Plan::getId)
                .containsExactlyInAnyOrder(
                        "7f2f4c70-3e1a-4e9b-9b5e-2b6e2e0a2001",
                        "7f2f4c70-3e1a-4e9b-9b5e-2b6e2e0a2002");
    }
}
```

Unit tests verify the generated model content. Integration tests should invoke the catalog endpoint with the real application configuration to verify that the framework has properly registered `CatalogService` and serialized the response correctly. Additionally, there should be tests verifying the link from `plan_id` in the catalog to the registry used by the provision use case, preventing situations where the catalog publishes a plan that the provisioning logic cannot recognize.

## 12. Common design mistakes

**Generating new IDs on every startup:** the platform sees the service or plan as a completely new entry after every deployment. Manage stable IDs in versioned configuration.

**Publishing an unprovisionable plan:** the catalog displays a choice that the provider adapter does not support. Share a single registry or source configuration for both the catalog and the provisioner.

**Overstating capability flags:** the service advertises bindable or plan updateable but lacks the handler or implementation policy. Test catalog flags alongside their corresponding endpoints and use cases.

**Using metadata instead of protocol fields:** the platform cannot interpret a custom metadata key as a standard capability. Use OSB API fields for their intended purpose and use metadata only for supplementary information.

**Deleting a plan that still has instances:** the broker can no longer look up the configuration to update or deprovision old instances. Keep compatible definitions or store a plan/version snapshot attached to the instance.

**Putting sensitive information into the catalog:** the catalog may be cached by the platform or displayed broadly. Publish only service descriptive information, not credentials or sensitive internal endpoints.

## 13. Sequence for building a catalog for a new broker

When building a catalog for `SPRING_CLOUD_SERVICE_BROKER`, you can follow this sequence:

1. List the types of services the broker can actually manage, such as PostgreSQL, Redis, or object storage.
2. Define the ID, name, description, and capabilities of each service definition.
3. Define the plans for each service based on real differences in resources, features, deployment regions, or operational policies.
4. Assign stable IDs to each plan and define a registry mapping IDs to business configurations.
5. Define the parameter schemas and metadata to be published.
6. Implement the `CatalogService` bean returning the catalog according to the models of the Spring Cloud Open Service Broker version in use.
7. Test the catalog, verify capability flags, and cross-check every plan against provision/update/deprovision logic.
8. Manage catalog changes following compatibility principles so existing instances continue to operate smoothly.

When `Catalog`, `ServiceDefinition`, and `Plan` are clearly designed, the platform can accurately discover services and plans, and the broker can map identifiers in requests to consistent provisioning policies. This forms the foundation for safely implementing provision, update, bind, and deprovision operations in subsequent parts of the service broker.
