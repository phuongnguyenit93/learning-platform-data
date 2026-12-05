# Creating a Catalog bean with Java builders

The catalog is the directory that a service broker publishes to a service-consuming platform. The catalog informs the platform which services the broker provides, what plans each service has, whether a service supports binding, and several other capabilities the platform needs to know before requesting resource provisioning. In Spring Cloud Open Service Broker, an application can build `Catalog`, `ServiceDefinition`, and `Plan` models using Java builders and expose that catalog via `CatalogService`.

With the `SPRING_CLOUD_SERVICE_BROKER` module, the catalog serves as the public contract between the broker and a platform such as Cloud Foundry or an OSB-compatible platform. The catalog must accurately reflect the capabilities the broker actually implements. If you declare a plan or capability that the backend cannot execute, the platform may send requests that are valid according to the catalog but fail during provision, update, or binding in the broker.

## 1. Catalog, service definition, and plan

The OSB API represents the catalog at three primary levels:

| Component | Role | Example |
|---|---|---|
| `Catalog` | Collection of services published by the broker | Catalog of a broker managing databases and object storage |
| `ServiceDefinition` | A service type with an identifier and capabilities | PostgreSQL Database, Redis Cache |
| `Plan` | A specific configuration or service tier belonging to a service | Basic, Standard, High Availability |

A service definition typically includes details such as `id`, `name`, `description`, `bindable`, `plans`, `tags`, `metadata`, `requires`, and related capabilities. Each plan has its own identifier, name, description, `free` attribute, and metadata. These fields help the platform display options to users and determine which operations the broker supports.

For example, a catalog can be structured as follows:

```text
Catalog
└── ServiceDefinition: PostgreSQL Database
    ├── id: 8f2f1f8a-...
    ├── bindable: true
    ├── plans
    │   ├── Plan: basic
    │   └── Plan: high-availability
    └── metadata
        ├── displayName
        └── imageUrl
```

`Catalog` is not where the state of individual instances is stored. It describes the offerings the broker can provide. Instance, binding, and operation states are managed in separate lifecycle components. When a user selects a service and a plan, the platform sends the corresponding IDs in the provision request; the broker uses those stable IDs to determine which configuration to allocate.

## 2. Why use Java builders

Builders allow constructing nested models without calling long constructors with many parameters. Each object clearly shows the properties being configured, and `build()` produces the finished object to place into the catalog.

A typical organization is:

1. Create each `Plan` with its ID, name, description, and metadata.
2. Group the plans into a `ServiceDefinition`.
3. Group the service definitions into a `Catalog`.
4. Register `Catalog` and `CatalogService` in the Spring application context.

Spring Cloud Open Service Broker model classes typically reside in the `org.springframework.cloud.servicebroker.model.catalog` package; `CatalogService` belongs to the framework's service extension layer. Exact package names and builder APIs must match the dependency version your application uses.

## 3. Building a Plan with builders

A plan defines a service provisioning option. For instance, two plans `basic` and `high-availability` may differ in storage capacity, replica count, backups, or availability commitments. Actual provisioning parameters must map consistently to provisioning logic.

Example creating two plans:

```java
import org.springframework.cloud.servicebroker.model.catalog.Plan;

import java.util.Map;

public final class BrokerPlans {

    private BrokerPlans() {
    }

    public static Plan basic() {
        return Plan.builder()
                .id("3a1f5d2e-9b42-4f50-a31c-000000000001")
                .name("basic")
                .description("Database for development environments and small workloads")
                .free(true)
                .metadata(Map.of(
                        "displayName", "Basic",
                        "bullets", java.util.List.of(
                                "1 database",
                                "10 GB initial storage")))
                .build();
    }

    public static Plan highAvailability() {
        return Plan.builder()
                .id("3a1f5d2e-9b42-4f50-a31c-000000000002")
                .name("high-availability")
                .description("Database with redundancy for production workloads")
                .free(false)
                .metadata(Map.of(
                        "displayName", "High Availability",
                        "bullets", java.util.List.of(
                                "Primary and standby",
                                "Backups per operational policy")))
                .build();
    }
}
```

The IDs in the example are illustrative IDs. In a real system, service and plan IDs must remain stable across startups, deployments, and upgrades. Do not generate random UUIDs on every catalog call, because the platform stores service and plan IDs for reference in subsequent operations. Changing a display name usually has less impact than changing an ID; changing an ID can prevent existing instances from matching the current catalog definition.

The `free` attribute describes whether the plan is free according to catalog information. It does not replace quotas, cost controls, or authorization mechanisms. A plan marked as free still consumes infrastructure resources, and the broker must still enforce appropriate limits.

Metadata is typically used by the platform or user interface to display additional details such as friendly names, icons, short descriptions, or bullet points. Metadata should not be the sole place holding security configurations, secrets, or parameters required for provisioning. The broker must maintain explicit business configuration for each plan and validate the plan ID upon receiving requests.

## 4. Building ServiceDefinition

`ServiceDefinition` represents a type of service. It associates a stable service ID with a list of plans and advertises capabilities such as binding or plan updates.

```java
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;

import java.util.List;
import java.util.Map;

public final class BrokerServiceDefinitions {

    private BrokerServiceDefinitions() {
    }

    public static ServiceDefinition postgres() {
        return ServiceDefinition.builder()
                .id("8f2f1f8a-5c7b-4d0a-9f30-000000000001")
                .name("postgresql-database")
                .description("Broker-managed PostgreSQL database service")
                .bindable(true)
                .planUpdateable(true)
                .tags(List.of("database", "relational", "postgresql"))
                .metadata(Map.of(
                        "displayName", "PostgreSQL Database",
                        "longDescription", "Relational database provisioned by plan",
                        "providerDisplayName", "Example Platform Team"))
                .plans(List.of(
                        BrokerPlans.basic(),
                        BrokerPlans.highAvailability()))
                .build();
    }
}
```

Capabilities must accurately reflect the handlers the broker provides:

| Attribute | Meaning | Guarantee required in the broker |
|---|---|---|
| `bindable` | Whether the service supports creating bindings | Implements bind/unbind flows and manages corresponding binding information |
| `planUpdateable` | Whether the service allows updating plans | Handles updates and validates allowed plan transitions |
| `instancesRetrievable` | Whether the platform can request instance information | Capable of returning instance details according to the supported contract |
| `bindingsRetrievable` | Whether the platform can retrieve binding information | Capable of retrieving corresponding bindings |
| `requires` | Capabilities or environment requirements needed by the service | Advertises only requirements that both the broker and the integrated platform actually satisfy |

Do not declare `bindable=true` just because a database has a username and password. The broker must also have a workflow to create bindings, persist binding state, issue connection details securely, and revoke access on unbind. Similarly, `planUpdateable=true` requires the broker to perform plan updates according to policy, including validating transition eligibility and handling errors.

Builder method names may vary across library versions. Check the model API of your actual dependencies before using optional capabilities; do not add attributes unsupported by the framework version or the OSB contract being implemented.

## 5. Combining service definitions into a Catalog

Once you have the service definitions, build `Catalog` using its builder:

```java
import org.springframework.cloud.servicebroker.model.catalog.Catalog;

import java.util.List;

public final class BrokerCatalogFactory {

    private BrokerCatalogFactory() {
    }

    public static Catalog create() {
        return Catalog.builder()
                .serviceDefinitions(List.of(
                        BrokerServiceDefinitions.postgres()))
                .build();
    }
}
```

The catalog in the example has only one service definition. When the broker adds support for Redis, object storage, or message queues, the corresponding service definitions can be added to the list. Each service has its own ID and its own list of plans.

A critical principle is never allowing two services to share an ID or two plans within the same service to have duplicate IDs. IDs are the keys the platform uses for referencing; display names cannot substitute for IDs. You can maintain IDs in versioned configuration or a centralized catalog definition area to avoid accidentally generating new IDs when renaming classes or packages.

## 6. Registering the Catalog bean and CatalogService in Spring

Create `Catalog` in a `@Configuration` class so Spring manages it as a bean. Then provide a `CatalogService` that uses that catalog bean. `CatalogService` is the integration point that Spring Cloud Open Service Broker calls when the platform requests the catalog.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cloud.servicebroker.model.catalog.Catalog;
import org.springframework.cloud.servicebroker.service.CatalogService;
import reactor.core.publisher.Mono;

@Configuration
public class BrokerCatalogConfiguration {

    @Bean
    public Catalog brokerCatalog() {
        return BrokerCatalogFactory.create();
    }

    @Bean
    public CatalogService catalogService(Catalog brokerCatalog) {
        return () -> Mono.just(brokerCatalog);
    }
}
```

In this configuration:

- `brokerCatalog()` builds a catalog and registers it in the Spring context.
- Spring injects that same bean into the `catalogService(...)` method.
- `CatalogService` returns the catalog as a `Mono<Catalog>`, fitting the framework's reactive API.
- When the framework handles the OSB catalog endpoint, it invokes `CatalogService` and transforms the model into the protocol response.

This snippet demonstrates a common bean organization pattern. If the version of Spring Cloud Open Service Broker you use requires a different `CatalogService` implementation or provides specific auto-configuration, follow that version's API. Avoid registering multiple `CatalogService` beans unintentionally, as Spring may not know which bean to resolve or the application may publish an unexpected catalog.

Another option is creating the catalog directly inside `CatalogService`. However, separating `Catalog` into its own bean makes it easier to reuse in tests, configuration checks, and internal components that need to read the catalog. Whichever approach you choose, maintain a single clear source of catalog definitions to avoid discrepancies between the catalog endpoint and provisioning logic.

## 7. Static catalogs and dynamic catalogs

A static catalog fits when the list of services and plans changes alongside deployment releases. The application constructs the catalog once at startup and returns the same structure for catalog requests. This approach is simple, easy to test, and prevents the catalog from changing between consecutive platform reads.

A dynamic catalog fits when the broker needs to enable/disable services or plans by tenant, deployment region, quota, or operational configuration. In that case, `CatalogService` can fetch definitions from a repository or configuration source and construct the corresponding `Catalog`. However, consistency must be managed carefully:

- The same platform/tenant combination must see a stable definition over a defined period.
- Do not remove a plan currently used by existing instances without a clear compatibility and lifecycle policy.
- Do not synchronously query infrastructure systems on every catalog request just to check whether a service exists.
- Use time-bounded caching or versioned snapshots if the catalog source has latency.
- When the catalog changes, record the version or update timestamp to aid investigation and compatibility tracking.

Conceptual example for a dynamic catalog:

```java
@Bean
CatalogService dynamicCatalogService(CatalogRepository repository,
                                     CatalogMapper mapper) {
    return () -> repository.findEnabledDefinitions()
            .map(mapper::toCatalog);
}
```

This is an illustrative example; the return types of the repository and mapper must be designed according to the actual API. If the repository is blocking, do not invoke it directly on the reactive application's event loop. You can use a reactive repository or offload blocking work to an appropriate scheduler. Also avoid generating a new set of IDs or unpredictably altering plans on each catalog read.

## 8. Keeping the catalog consistent with provisioning logic

The catalog is only valuable when the broker can fulfill what the catalog advertises. Use the service and plan IDs from the catalog as lookup keys for provisioning business logic instead of duplicating plan names across multiple places.

For example, internal plan definitions can map to resource configurations:

| Plan ID | Example internal configuration | Expected outcome |
|---|---|---|
| `...0001` | 1 instance, 10 GB, basic backups | Database for development environments or small workloads |
| `...0002` | Primary/standby, scheduled backups | Redundant database for production |

When receiving a provision request, the broker needs to:

1. Verify whether `service_id` exists in the current catalog or an allowed catalog snapshot.
2. Locate `plan_id` inside the matching service definition.
3. Verify the plan is still permitted for provisioning for the tenant, region, and current operational state.
4. Translate the plan ID into a strongly typed business configuration.
5. Call the application service to provision the resource and persist the service ID, plan ID, and necessary definition version in instance state.

Do not use `displayName` or description to decide the resource type. Those fields exist for display and may vary by language. Provisioning logic must rely on stable IDs and controlled configuration.

If a plan is discontinued, you can hide it from the catalog for new creation requests while still retaining the ability to read, update, or deprovision instances created under the old plan according to your compatibility policy. Therefore, catalog lifecycle management must account for existing instance data, not only the list of new offerings.

## 9. Verifying the catalog before publishing

Before the broker serves a platform, verify the catalog's fundamental invariants. You can write unit tests for the factory or bean configuration:

```java
class BrokerCatalogFactoryTest {

    @Test
    void shouldExposePostgresServiceAndItsPlans() {
        Catalog catalog = BrokerCatalogFactory.create();

        assertThat(catalog.getServiceDefinitions())
                .hasSize(1);

        ServiceDefinition service = catalog.getServiceDefinitions().get(0);
        assertThat(service.getId())
                .isEqualTo("8f2f1f8a-5c7b-4d0a-9f30-000000000001");
        assertThat(service.isBindable()).isTrue();
        assertThat(service.getPlans())
                .extracting(Plan::getName)
                .containsExactly("basic", "high-availability");
    }
}
```

Accessor names in tests must match the model of the library version in use. The goal of the test is to lock down key public attributes: stable IDs, service/plan lists, ordering if meaningful, and advertised capabilities. Beyond unit tests, add HTTP tests through the catalog endpoint to verify that the framework serializes the model into OSB JSON as expected.

Checks should include:

- The catalog is non-empty if the broker is configured to provide at least one service.
- Service IDs and plan IDs are non-empty, stable, and unique within their respective scopes.
- Every service has valid plans meeting deployment requirements.
- `bindable`, `planUpdateable`, and other capabilities match actual handlers.
- Metadata has reasonable data types and sizes, containing no credentials or internal information.
- The catalog endpoint does not expose backend configurations, admin addresses, or secrets.
- The catalog returned by the endpoint is compatible with the service/plan IDs accepted by the provisioning logic.

## 10. Common mistakes when building a Catalog with builders

| Mistake | Consequence | Prevention |
|---|---|---|
| Generating random IDs on every startup | The platform sees a new service or plan after every deployment | Use stable IDs in configuration |
| Duplicate IDs across plans | The platform cannot distinguish choices or the broker maps incorrectly | Check uniqueness in catalog tests |
| Declaring `bindable=true` without a binding handler | The platform sends bind requests that the broker cannot handle properly | Advertise only implemented capabilities |
| Declaring plan updateable without handling updates | The platform may request plan changes that the broker cannot execute | Synchronize the catalog with `ServiceInstanceService` and update policies |
| Putting secrets into metadata | Sensitive data is exposed to the platform or users | Metadata should contain only public display information |
| Using display names to route provisioning | Renaming or translating text changes runtime behavior | Use stable service IDs and plan IDs |
| Dynamic catalog reading blocking backends on the event loop | Catalog requests block reactive processing | Use reactive access or an appropriate scheduler and caching |
| Unintentionally registering multiple `CatalogService` beans | Ambiguous bean resolution or inconsistent returned catalogs | Designate a single intentional catalog source |

## Conclusion

Building a Catalog bean using Java builders is a clean way to define the service contract that Spring Cloud Open Service Broker publishes to the platform. Construct `Plan` objects first, assemble them into `ServiceDefinition` instances, and place those service definitions into `Catalog`. Register the catalog and `CatalogService` in the Spring context, keep IDs stable, and advertise only capabilities the broker truly supports. When the catalog stays synchronized with provision, update, and binding logic, the platform can select services and plans consistently and the broker can manage resource lifecycles using the same definition.
