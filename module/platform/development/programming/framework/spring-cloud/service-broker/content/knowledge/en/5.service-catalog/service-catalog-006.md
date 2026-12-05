# Implementing CatalogService for catalogs from dynamic data sources

In a real-world service broker, the service catalog is often managed from a database, a configuration system, or an internal administration service. In that case, the broker must read the source data, transform it into the Open Service Broker API (OSB API) catalog model, and return it to the platform through the **GET /v2/catalog** endpoint.

Spring Cloud Open Service Broker (SCOSB) provides the **CatalogService** abstraction to handle this part. Instead of hardcoding the list of service offerings and plans in source code, you can implement a custom **CatalogService**, query the data source when needed, map records to **Catalog**, **ServiceDefinition**, and **Plan**, and return the result using the framework's reactive types.

This lesson focuses on organizing the data source, implementing **CatalogService**, keeping identifiers stable, handling catalog changes, caching, and testing. The scope falls under the **SPRING_CLOUD_SERVICE_BROKER** module, where the broker publishes the catalog and manages provision, update, binding, and deprovision operations per the OSB API.

## 1. Where does CatalogService fit in the processing flow?

The platform does not read the broker's catalog management database directly. The platform sends an HTTP request to the broker. The controller provided by SCOSB receives the request, calls **CatalogService**, and converts the result into an OSB API response.

~~~mermaid
flowchart LR
    A["Administrator / service management system"] -->|"Updates offerings and plans"| D[("Catalog data source")]
    D --> R["CatalogRepository"]
    R --> C["Custom CatalogService"]
    C --> M["Catalog / ServiceDefinition / Plan"]
    P["Platform"] -->|"GET /v2/catalog"| H["SCOSB Catalog Controller"]
    H --> C
    C --> H
    H -->|"200 OK + catalog JSON"| P
~~~

Each component has a distinct responsibility:

| Component | Responsibility |
|---|---|
| Catalog data source | Stores service offerings, plans, publication status, descriptions, and display attributes |
| Repository or client | Queries the database, config store, or management API |
| CatalogService | Coordinates queries, transforms source data into SCOSB models, and handles not-found cases |
| SCOSB controller | Receives OSB API requests, calls the service, and builds the HTTP response |
| Platform | Reads the catalog and displays selectable services and plans |

**CatalogService** belongs to the broker's business layer. It does not create databases or issue credentials to applications. It solely describes the offerings and plans that the broker publishes. Provision, update, and binding operations will use the service and plan IDs defined in the catalog.

## 2. Understanding the CatalogService contract

In Spring Cloud Open Service Broker, the **org.springframework.cloud.servicebroker.service.CatalogService** interface provides two main operations:

| Method | Return type | Purpose |
|---|---|---|
| **getCatalog()** | **Mono<Catalog>** | Returns the entire catalog of service offerings published by the broker |
| **getServiceDefinition(serviceId)** | **Mono<ServiceDefinition>** | Looks up a single service definition by ID |

**getCatalog()** is used by the controller to handle catalog retrieval requests. The result contains the list of service offerings and the plans within each offering.

**getServiceDefinition(serviceId)** enables the framework and business components to look up the service definition matching an ID. If the ID does not exist, the implementation should return an empty publisher by returning **Mono.empty()**; never fabricate a dummy service definition to let a request proceed.

Core data types reside in the **org.springframework.cloud.servicebroker.model.catalog** package:

- **Catalog**: the collection of service offerings published by the broker.
- **ServiceDefinition**: describes a service type, including ID, name, description, binding capability, and list of plans.
- **Plan**: describes a configuration option of a service offering, including ID, name, description, and attributes such as whether the plan is free or paid.

SCOSB return types use Reactor. Therefore, implementations should return **Mono** and **Flux** in a manner suited to the data source. With Spring Data R2DBC or reactive clients, publishers can be composed directly. With blocking JPA or JDBC, blocking operations must be offloaded to an appropriate scheduler rather than executed on the WebFlux event loop.

## 3. Choosing a dynamic data source

The catalog can be loaded from various sources. Choosing the source depends on how service governance is organized:

| Source | When suitable | Key considerations |
|---|---|---|
| Relational database | Offerings and plans are managed via an admin portal or approval workflow | Requires transactions, efficient queries, and a data publication mechanism |
| Reactive database like R2DBC | The broker uses WebFlux or wants non-blocking I/O | Repository must return publishers and manage connection pools |
| Config store or configuration files | Small catalog that changes alongside release processes | Needs controlled reloads and configuration validation before applying |
| Service management system API | Catalog is managed by another control plane | Needs timeouts, bounded retries, authentication, and caching |
| Internal registry | Multiple brokers or product teams share offering data | Requires schema versioning and consistency management |

The examples in this lesson use a reactive repository as the data source. The data structure can consist of two record groups:

| Record | Suggested fields | Meaning |
|---|---|---|
| Service offering | id, name, description, bindable, published | A type of service the broker can provide |
| Service plan | id, service_id, name, description, free, enabled | A configuration choice belonging to an offering |

Sample data:

~~~text
service_offering
+----------------+-------------+-------------------------------+----------+-----------+
| id             | name        | description                   | bindable | published |
+----------------+-------------+-------------------------------+----------+-----------+
| svc-postgresql | postgresql  | Managed PostgreSQL database  | true     | true      |
| svc-redis      | redis       | Managed Redis cache           | true     | true      |
+----------------+-------------+-------------------------------+----------+-----------+

service_plan
+----------------+----------------+-----------+------------------------------+-------+---------+
| id             | service_id     | name      | description                  | free  | enabled |
+----------------+----------------+-----------+------------------------------+-------+---------+
| plan-pg-small  | svc-postgresql | small     | Small PostgreSQL instance    | false | true    |
| plan-pg-large  | svc-postgresql | large     | Large PostgreSQL instance    | false | true    |
| plan-rd-basic  | svc-redis      | basic     | Basic Redis cache            | true  | true    |
+----------------+----------------+-----------+------------------------------+-------+---------+
~~~

An ID is a business identifier used throughout the service lifecycle. Never derive IDs from display names in a way that changes when an administrator renames an offering or plan. For example, if the display name changes from **postgresql** to **postgres**, the ID **svc-postgresql** must remain unchanged so existing service instances can still reference it.

## 4. Creating data models for the repository

First, define internal data types representing offerings and plans. This is an illustrative model; a project can replace it with JPA entities, R2DBC entities, or DTOs received from an admin API.

~~~java
import java.util.List;

public record PlanRecord(
        String id,
        String name,
        String description,
        boolean free
) {
}

public record OfferingRecord(
        String id,
        String name,
        String description,
        boolean bindable,
        List<PlanRecord> plans
) {
}
~~~

The repository provides two read methods:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface CatalogRepository {

    // Retrieve only published offerings along with enabled plans.
    Flux<OfferingRecord> findPublished();

    // Look up by stable ID, possibly including unpublished offerings
    // to support lifecycle checks for existing instances.
    Mono<OfferingRecord> findById(String serviceId);
}
~~~

In a real application, the repository can join offerings with their plan lists or query them separately. Avoid N+1 queries: if the catalog has many offerings, do not issue an extra query per offering without an optimization plan. You can load data via a join query, a batch query by service ID list, or an aggregated projection.

**findPublished()** filters data intended for publication to the platform. Only approved offerings and active plans appear in the catalog. **findById()** handles looking up a service definition by ID; depending on lifecycle policies, the data source may retain unpublished offerings so the broker can still process existing instances.

## 5. Implementing a custom CatalogService

When the catalog is stored in a dynamic data source, implement a Spring bean fulfilling the **CatalogService** interface. The example below uses a reactive repository to avoid blocking the execution thread.

~~~java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.cloud.servicebroker.model.catalog.Catalog;
import org.springframework.cloud.servicebroker.model.catalog.Plan;
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;
import org.springframework.cloud.servicebroker.service.CatalogService;

import reactor.core.publisher.Mono;

@Service
public class DynamicCatalogService implements CatalogService {

    private final CatalogRepository repository;

    public DynamicCatalogService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Override
    public Mono<Catalog> getCatalog() {
        return repository.findPublished()
                .map(this::toServiceDefinition)
                .collectList()
                .map(definitions -> Catalog.builder()
                        .serviceDefinitions(definitions)
                        .build());
    }

    @Override
    public Mono<ServiceDefinition> getServiceDefinition(String serviceId) {
        return repository.findById(serviceId)
                .map(this::toServiceDefinition);
    }

    private ServiceDefinition toServiceDefinition(OfferingRecord offering) {
        List<Plan> plans = offering.plans().stream()
                .map(plan -> Plan.builder()
                        .id(plan.id())
                        .name(plan.name())
                        .description(plan.description())
                        .free(plan.free())
                        .build())
                .toList();

        return ServiceDefinition.builder()
                .id(offering.id())
                .name(offering.name())
                .description(offering.description())
                .bindable(offering.bindable())
                .plans(plans)
                .build();
    }
}
~~~

Implementation breakdown:

1. **Constructor injection:** the repository is injected by Spring into the service. Consequently, the catalog conversion logic can be tested independently with a fake or mock repository.
2. **Reading published data:** **findPublished()** returns only offerings permitted to appear on the platform.
3. **Mapping each offering:** **map(this::toServiceDefinition)** transforms each source record into a **ServiceDefinition**.
4. **Collecting the list:** **collectList()** gathers the service definitions into a complete list for a catalog response.
5. **Building Catalog:** **Catalog.builder()** creates the response object that the SCOSB controller serializes to JSON.
6. **Lookup by ID:** **getServiceDefinition()** uses the same mapping function so looked-up data shares the exact structure as catalog data.

The critical point is that both methods apply the same conversion rules. If **getCatalog()** publishes one service definition while **getServiceDefinition()** produces different plans or attributes, the platform might see one configuration in the catalog while the broker processes requests using another.

In a project using a static catalog, you can provide a **Catalog** bean and use **BeanCatalogService** to wrap that catalog. When dynamic data from a repository or API is needed, use a custom implementation like the example above. Avoid registering multiple competing **CatalogService** beans; explicitly designate which bean serves as the catalog source used by the controller.

## 6. Reading the catalog from a blocking data source

Not every system uses a reactive database. If the existing data source is blocking JPA/JDBC or a blocking SDK, you can still return **Mono<Catalog>**, provided you defer the read operation and offload it to a scheduler dedicated to blocking I/O.

Example adapter for a blocking repository:

~~~java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.cloud.servicebroker.model.catalog.Catalog;
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;
import org.springframework.cloud.servicebroker.service.CatalogService;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
public class BlockingCatalogAdapter implements CatalogService {

    private final BlockingCatalogRepository repository;
    private final CatalogMapper mapper;

    public BlockingCatalogAdapter(
            BlockingCatalogRepository repository,
            CatalogMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public Mono<Catalog> getCatalog() {
        return Mono.fromCallable(repository::findPublished)
                .subscribeOn(Schedulers.boundedElastic())
                .map(mapper::toCatalog);
    }

    @Override
    public Mono<ServiceDefinition> getServiceDefinition(String serviceId) {
        return Mono.fromCallable(() -> repository.findById(serviceId))
                .subscribeOn(Schedulers.boundedElastic())
                .flatMap(Mono::justOrEmpty)
                .map(mapper::toServiceDefinition);
    }
}
~~~

In this example, **Mono.fromCallable()** defers the repository call until subscription. **subscribeOn(Schedulers.boundedElastic())** shifts the blocking work onto an appropriate scheduler. **flatMap(Mono::justOrEmpty)** converts a potentially null result into an empty publisher when the ID is not found.

Do not use **Mono.just(repository.findPublished())** for a blocking call. The repository expression executes eagerly when creating the Mono, causing blocking work to still run on the caller thread. Also do not use **Schedulers.parallel()** for blocking JDBC/JPA work.

When choosing a new storage technology for a WebFlux broker, a reactive repository generally keeps the execution pipeline more uniform. However, there is no need to rewrite the entire system to reactive solely for catalog construction; a clearly bounded blocking adapter remains a valid solution.

## 7. Catalog returned to the platform

When the platform calls **GET /v2/catalog**, the SCOSB controller calls **CatalogService.getCatalog()** and serializes the result to JSON according to the OSB API.

Condensed example response from the data in the previous section:

~~~json
{
  "services": [
    {
      "id": "svc-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plans": [
        {
          "id": "plan-pg-small",
          "name": "small",
          "description": "Small PostgreSQL instance",
          "free": false
        },
        {
          "id": "plan-pg-large",
          "name": "large",
          "description": "Large PostgreSQL instance",
          "free": false
        }
      ]
    },
    {
      "id": "svc-redis",
      "name": "redis",
      "description": "Managed Redis cache",
      "bindable": true,
      "plans": [
        {
          "id": "plan-rd-basic",
          "name": "basic",
          "description": "Basic Redis cache",
          "free": true
        }
      ]
    }
  ]
}
~~~

Several attributes must be understood properly:

- **id** is the stable identifier the platform uses to reference the offering in subsequent requests.
- **name** is a user-friendly name for the CLI or marketplace UI. Do not use this name as a key in place of the ID.
- **bindable** indicates whether the service supports binding. Publish **true** only when the broker actually implements the corresponding bind and unbind flows.
- **plans** are options belonging to the offering. Each plan has a stable ID and describes a configuration the broker can provision.
- **free** indicates whether the plan is paid or free per catalog metadata; this field does not replace the broker's billing system or quota enforcement.

The catalog is public data for the platform and users authorized to view the marketplace. Never put passwords, tokens, API keys, internal management endpoints, or provider secrets into **description**, **metadata**, plan names, or other catalog fields.

## 8. Handling catalog changes over time

The advantage of a dynamic catalog is that administrators can add offerings, toggle plans, or update descriptions without rebuilding the broker. However, catalog changes must be managed as contract changes shared between the platform and the broker.

### Adding a service offering or plan

A publication workflow can include:

1. An administrator creates an offering and one or more plans in the management system.
2. The system verifies there are no duplicate IDs, names are valid, plans belong to the right offering, and required attributes are present.
3. The offering transitions to the **published** state after approval.
4. **getCatalog()** reads the new snapshot and includes the offering in the response.
5. The platform re-queries the catalog on its schedule or sync cycle, then displays the new service and plans.

### Discontinuing a plan or offering

When a plan is no longer offered for new instances, you can set **enabled=false** to exclude the plan from the catalog. When an offering stops accepting new provisions, set **published=false** to stop advertising it.

Do not physically delete records still referenced by existing service instances immediately. An instance may have been created from a retired plan and still need to be fetched, updated per policy, or deprovisioned. Retain ID history and necessary plan information to manage existing resource lifecycles. Provisioning business logic must re-check publication status to reject new creation requests for offerings no longer accepting registrations.

### Updating descriptions and plan configurations

Display fields such as description or metadata can be updated, while considering the impact on platforms caching the catalog. Do not change IDs solely because a display name changes. If a change alters configuration semantics incompatibly, consider creating a new plan ID and deprecating the old plan on a defined timeline.

Per the OSB API, platforms may poll the catalog periodically. When comparing catalog versions, platforms must use service offering and service plan IDs to identify resources; description and name fields may change. Thus, IDs must stay stable across publications. [Open Service Broker API Specification — Catalog Management](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md).

## 9. Catalog caching and consistency

Querying a database or admin API on every request can increase latency for **GET /v2/catalog**. The catalog typically changes far less frequently than platforms read it, so you can cache a validated snapshot.

A common strategy:

~~~mermaid
flowchart TD
    A["Catalog data source"] --> B["Load data and validate"]
    B --> C{"Valid snapshot?"}
    C -->|"Yes"| D["Create new Catalog snapshot"]
    D --> E["Atomically swap active snapshot"]
    C -->|"No"| F["Log error, keep last known good snapshot per policy"]
    P["GET /v2/catalog"] --> G["CatalogService"]
    G --> H["Read current snapshot"]
    E --> H
    F --> H
    H --> R["Catalog response"]
~~~

Caching can be implemented with Caffeine, a distributed cache, or an in-memory snapshot updated from admin events. Regardless of the tool chosen, clearly define:

- **TTL or refresh interval:** how often the catalog is refreshed.
- **Invalidation:** which events invalidate the cache when an offering or plan changes.
- **Atomic snapshots:** in-flight requests see only a complete catalog version, never half-old and half-new data.
- **Last known good:** when the data source experiences a transient failure, whether serving the latest valid snapshot is allowed or an error must be reported.
- **Observability:** record the last successful refresh time, snapshot age, number of offerings/plans, and refresh failure counts.

Never turn a data source error into an empty catalog. An empty response can cause the platform to assume the broker has actively withdrawn all offerings. If the data source is unreachable, apply a clear policy: serve the latest valid snapshot if within acceptable staleness bounds, or return an appropriate server error so the platform retries. Emit logs and metrics so operations teams know the catalog is stale.

## 10. Ensuring catalog consistency with provisioning and plans

The catalog is not just display data. The platform uses IDs from the catalog to send provision, update, and binding requests. Therefore, the broker must ensure the data published by **CatalogService** aligns with the lifecycle handling services.

Several principles:

- Service and plan IDs must be stable; never reuse an old ID for a product with a different meaning.
- Each plan must belong to the right service offering; the repository must not associate a plan with the wrong service.
- Offerings declaring **bindable=true** must have a corresponding binding implementation.
- Advertise only plans that the broker can actually provision according to the described configuration.
- When retiring offerings or plans, keep historical data needed to recognize previously created instances.
- Provisioning logic must re-validate offering/plan status at execution time; do not blindly trust a catalog cached by the platform.
- If a plan configuration changes, clearly define whether the change applies only to new instances or also to existing ones.

For example: the **plan-pg-small** plan had a 20 GB limit at the time of provisioning. If an administrator updates the plan description to 50 GB without changing the ID, the broker must decide the upgrade policy. If 50 GB applies only to new instances, old instance records must store the actual provisioned configuration. If a change alters the plan's semantics or cost, creating a new ID generally prevents misunderstandings between the platform and the broker.

## 11. Testing CatalogService

You can test the service independently using a mock repository and Reactor Test. Key test cases include a populated catalog, an empty catalog, a non-existent service ID, hidden offerings, and data source errors.

Testing example using JUnit and StepVerifier:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class DynamicCatalogServiceTest {

    private final CatalogRepository repository =
            Mockito.mock(CatalogRepository.class);

    private final DynamicCatalogService service =
            new DynamicCatalogService(repository);

    @Test
    void shouldReturnOnlyPublishedOfferings() {
        OfferingRecord offering = new OfferingRecord(
                "svc-postgresql",
                "postgresql",
                "Managed PostgreSQL database",
                true,
                List.of(new PlanRecord(
                        "plan-pg-small",
                        "small",
                        "Small PostgreSQL instance",
                        false))
        );

        when(repository.findPublished()).thenReturn(Flux.just(offering));

        StepVerifier.create(service.getCatalog())
                .assertNext(catalog -> {
                    assertThat(catalog.getServiceDefinitions()).hasSize(1);
                    assertThat(catalog.getServiceDefinitions().get(0).getId())
                            .isEqualTo("svc-postgresql");
                    assertThat(catalog.getServiceDefinitions().get(0).getPlans())
                            .hasSize(1);
                })
                .verifyComplete();
    }

    @Test
    void shouldReturnEmptyWhenServiceIdDoesNotExist() {
        when(repository.findById("unknown-service")).thenReturn(Mono.empty());

        StepVerifier.create(service.getServiceDefinition("unknown-service"))
                .verifyComplete();
    }
}
~~~

The tests above verify basic mapping and the missing-service case. In a real project, add:

| Test case | Expected result |
|---|---|
| No published offerings | Valid catalog with an empty `services` list |
| Offering with multiple plans | All valid plans appear under the correct offering |
| Disabled plan | Does not appear in the published catalog |
| Duplicate offering ID | Data is rejected on publish or validation reports an error |
| Plan referencing non-existent service | Invalid snapshot is not published |
| Data source timeout | Error is logged; configured cache policy is applied |
| Unpublished offering with remaining instances | Catalog does not advertise it for new use; existing instance lifecycles still resolve |
| Catalog changes during a request | Each response receives a consistent snapshot |

In addition to unit tests, run HTTP integration tests via **GET /v2/catalog** to verify that the SCOSB controller serializes the response properly, API version headers are checked, and data source errors are mapped appropriately. Contract tests with the platform or an OSB API test suite help uncover discrepancies between the catalog and actual provisioning behavior.

## 12. Common mistakes when implementing a dynamic catalog

**Changing catalog IDs when renaming.** The platform may treat the old and new offerings as two separate services. Keep IDs stable and update only name/description fields when appropriate.

**Filtering data only in getCatalog() while looking up IDs from a different source.** The two methods may return inconsistent configurations. Share the same mapping rules and authoritative data source.

**Using a blocking repository on the WebFlux event loop.** This degrades throughput and blocks requests. Use a reactive repository or offload blocking I/O using a bounded elastic scheduler.

**Returning an empty catalog on database failure.** The platform may mistakenly conclude the broker no longer offers any services. Serve the last known good snapshot per policy or return a controlled server error.

**Deleting plans immediately upon retiring them.** Provisioned instances may still need plan data for fetch, update, or deprovision. Use a retired/disabled status and retain necessary history.

**Putting credentials into metadata.** The catalog may be cached by the platform and visible to many users. Include only non-sensitive descriptive details in the catalog; issue credentials solely through controlled binding flows.

**Not validating data before publishing.** Duplicate IDs, orphaned plans, or offerings marked bindable without binding support can cause the platform to receive an unusable catalog. Validation must run before swapping the active snapshot.

## Conclusion

To implement **CatalogService** with a dynamic data source, separate the data source, repository, model mapping layer, and SCOSB interface. **getCatalog()** loads published offerings and converts them into **Catalog**; **getServiceDefinition()** looks up by stable ID so lifecycle operations use the exact same definition. As data changes, manage publication states, retain history for existing instances, cache consistent snapshots, and verify the catalog using unit tests and HTTP contract tests. As a result, the broker can update its catalog from administrative data while preserving a stable contract with the platform.

## References

- [Spring Cloud Open Service Broker — Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/)
- [Spring Cloud Open Service Broker — CatalogService API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/service/CatalogService.html)
- [Spring Cloud Open Service Broker — BeanCatalogService API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/service/BeanCatalogService.html)
- [Spring Cloud Open Service Broker — Catalog model API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/model/catalog/Catalog.html)
- [Spring Cloud Open Service Broker — ServiceDefinition model API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/model/catalog/ServiceDefinition.html)
- [Open Service Broker API Specification — Catalog Management](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md)
