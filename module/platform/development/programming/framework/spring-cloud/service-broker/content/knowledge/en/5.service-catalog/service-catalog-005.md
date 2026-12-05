# Declaring a catalog with YAML or properties

The service catalog is the description of the services and service plans that a service broker provides to a platform. When the platform calls the Open Service Broker API (OSB API) catalog endpoint, the broker returns the list of services, plans, and capabilities the platform needs to know before users request resource provisioning.

With Spring Cloud Open Service Broker, OSB communication is supported by the framework through abstractions such as Catalog and CatalogService. In real-world applications, catalog details can be managed outside the source code using YAML or application.properties. This approach lets operations teams adjust display names, descriptions, plans, or service capabilities per environment without directly modifying lifecycle processing logic.

Two things must be distinguished: Spring Boot provides mechanisms to read YAML/properties and bind data into configuration beans; Spring Cloud Open Service Broker provides the contract for the application to return the catalog over the OSB API. The application must bridge those two parts with a CatalogService or corresponding adapter. Do not assume that arbitrary custom YAML keys automatically become a catalog without a binding and conversion layer.

## 1. Role of the service catalog

The service catalog is the list of services published by the broker. Each service describes a type of service that can be provisioned, such as PostgreSQL, Redis, or RabbitMQ. Each service can offer one or more plans to represent different resource levels, features, or policies.

For example, a broker provides PostgreSQL with two plans:

- small: a database for development or testing environments, with resource limits.
- production: a database for production applications, with larger capacity and an appropriate backup policy.

The platform retrieves the catalog before displaying options to users. When a user selects a service and plan, the platform sends the corresponding identifiers in the provision request. Thus, the catalog is the contract describing the choices the broker accepts.

General flow:

~~~mermaid
flowchart TD
    C[YAML or application.properties] --> B[Spring Boot Configuration Binding]
    B --> P[BrokerCatalogProperties]
    P --> A[Catalog Adapter / CatalogService]
    A --> M[OSB Catalog model]
    M --> E[GET /v2/catalog]
    E --> R[Platform receives list of services and plans]
~~~

In this architecture, the configuration file holds declarative data; the configuration bean represents that data in the application; CatalogService maps the data to the framework's catalog model; and the framework publishes the result through the OSB endpoint.

## 2. Catalog data structure

An OSB catalog typically has a top-level structure containing a `services` attribute. Each element in the `services` array represents a service definition. Each service definition has a list of `plans`.

Condensed JSON example that the catalog endpoint might return:

~~~json
{
  "services": [
    {
      "id": "a3f7b20d-9f31-4e83-8b8a-8a3e5d7b1001",
      "name": "postgresql",
      "description": "PostgreSQL database service",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "b4a8c31e-0a42-4f94-9c9b-9b4f6e8c2001",
          "name": "small",
          "description": "Small plan for development"
        },
        {
          "id": "c5b9d42f-1b53-40a5-adac-ac507f9d3001",
          "name": "production",
          "description": "Plan for production environments"
        }
      ]
    }
  ]
}
~~~

Common fields:

| Field | Level | Meaning |
|---|---|---|
| id | Service | Stable identifier of the service definition |
| name | Service | Service name displayed in the catalog |
| description | Service | Description of the service's functionality |
| bindable | Service | Indicates whether the service supports creating bindings |
| plan_updateable | Service | Indicates whether the service supports updating plans |
| plans | Service | List of plans offered by the service |
| id | Plan | Stable identifier of the plan |
| name | Plan | Plan name |
| description | Plan | Description of the plan's resources or characteristics |

Service and plan identifiers matter more than display names. The platform uses these IDs in provision, update, and deprovision requests. Therefore, IDs must remain stable across deployments. If you change IDs arbitrarily, already created service instances may reference an identifier no longer recognized by the broker.

Names and descriptions can be adjusted to be clearer for users, while keeping their meaning consistent. The plan name `small` should not be used for a large production configuration if that misleads users about the service's capabilities.

## 3. Designing catalog configuration with YAML

YAML fits well when the catalog has a nested structure such as services containing multiple plans. Lists of services and plans are visually clear, easy to review, and avoid repeating property names.

We can create a dedicated application configuration namespace, such as `broker.catalog`. This namespace is a project choice for managing the catalog; it is not a guarantee that the framework automatically reads a property with that name.

Example `application.yml` file:

~~~yaml
broker:
  catalog:
    services:
      - id: a3f7b20d-9f31-4e83-8b8a-8a3e5d7b1001
        name: postgresql
        description: PostgreSQL database service
        bindable: true
        plan-updateable: true
        plans:
          - id: b4a8c31e-0a42-4f94-9c9b-9b4f6e8c2001
            name: small
            description: Small plan for development
          - id: c5b9d42f-1b53-40a5-adac-ac507f9d3001
            name: production
            description: Plan for production environments

      - id: d6cae530-2c64-41b6-bebd-bd6180ae4001
        name: redis
        description: In-memory data storage service
        bindable: true
        plan-updateable: false
        plans:
          - id: e7dbf641-3d75-42c7-cfce-ce7291bf5001
            name: cache-small
            description: Small capacity cache plan
~~~

YAML uses hyphens to denote list items. Each service has its own list of plans. Nesting lists this way helps administrators clearly see which plans belong to which service.

Several rules should be applied:

- Every service has a unique ID in the catalog.
- Every plan has a unique ID within the catalog scope and is attached to the right service.
- A service with `bindable` set to false should not advertise a binding workflow as if it were supported.
- Only set `plan-updateable` to true when the broker actually implements plan switching for that service.
- Do not put passwords, tokens, sensitive internal URLs, or instance connection details into the catalog.
- Keep IDs consistent across development, staging, and production if those environments represent the same service definition.

The catalog describes capabilities advertised by the broker, not proof that resources already exist. Concrete resources are only created when the platform sends a provision request.

## 4. Declaring the same catalog with application.properties

If the project uses `application.properties`, Spring Boot supports representing lists using bracketed indices. Equivalent example for the PostgreSQL section above:

~~~properties
broker.catalog.services[0].id=a3f7b20d-9f31-4e83-8b8a-8a3e5d7b1001
broker.catalog.services[0].name=postgresql
broker.catalog.services[0].description=PostgreSQL database service
broker.catalog.services[0].bindable=true
broker.catalog.services[0].plan-updateable=true

broker.catalog.services[0].plans[0].id=b4a8c31e-0a42-4f94-9c9b-9b4f6e8c2001
broker.catalog.services[0].plans[0].name=small
broker.catalog.services[0].plans[0].description=Small plan for development

broker.catalog.services[0].plans[1].id=c5b9d42f-1b53-40a5-adac-ac507f9d3001
broker.catalog.services[0].plans[1].name=production
broker.catalog.services[0].plans[1].description=Plan for production environments
~~~

Index 0 identifies the first service; `plans[0]` and `plans[1]` identify the plans inside that service. If Redis is added as a second service, it can be declared at `services[1]`.

| YAML | application.properties |
|---|---|
| services: first element | services[0] |
| plans: first element of the service | services[0].plans[0] |
| plans: second element of the service | services[0].plans[1] |
| plan-updateable: true | plan-updateable=true |

Properties work well for flat configurations or environments with key-value management systems. When a catalog has many services and plans, the line count grows quickly; YAML is generally easier to read and review.

Do not declare the same catalog in both YAML and properties with conflicting values. Spring Boot has a precedence order among configuration sources; if two sources define the same property, the final value depends on the higher-priority source. Manage a single primary source per environment.

## 5. Binding YAML or properties configuration into Java

Spring Boot does not automatically turn the `broker.catalog` structure into an OSB `Catalog` object. You must create a configuration class with `@ConfigurationProperties` to bind the data into Java objects.

Example `BrokerCatalogProperties` class:

~~~java
package com.example.broker.catalog;

import java.util.ArrayList;
import java.util.List;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;

@ConfigurationProperties(prefix = "broker.catalog")
@Validated
public class BrokerCatalogProperties {

    @NotEmpty
    @Valid
    private List<ServiceEntry> services = new ArrayList<>();

    public List<ServiceEntry> getServices() {
        return services;
    }

    public void setServices(List<ServiceEntry> services) {
        this.services = services;
    }

    public static class ServiceEntry {

        @NotBlank
        private String id;

        @NotBlank
        private String name;

        @NotBlank
        private String description;

        private boolean bindable;

        private boolean planUpdateable;

        @NotEmpty
        @Valid
        private List<PlanEntry> plans = new ArrayList<>();

        public String getId() {
            return id;
        }

        public void setId(String id) {
            this.id = id;
        }

        public String getName() {
            return name;
        }

        public void setName(String name) {
            this.name = name;
        }

        public String getDescription() {
            return description;
        }

        public void setDescription(String description) {
            this.description = description;
        }

        public boolean isBindable() {
            return bindable;
        }

        public void setBindable(boolean bindable) {
            this.bindable = bindable;
        }

        public boolean isPlanUpdateable() {
            return planUpdateable;
        }

        public void setPlanUpdateable(boolean planUpdateable) {
            this.planUpdateable = planUpdateable;
        }

        public List<PlanEntry> getPlans() {
            return plans;
        }

        public void setPlans(List<PlanEntry> plans) {
            this.plans = plans;
        }
    }

    public static class PlanEntry {

        @NotBlank
        private String id;

        @NotBlank
        private String name;

        @NotBlank
        private String description;

        public String getId() {
            return id;
        }

        public void setId(String id) {
            this.id = id;
        }

        public String getName() {
            return name;
        }

        public void setName(String name) {
            this.name = name;
        }

        public String getDescription() {
            return description;
        }

        public void setDescription(String description) {
            this.description = description;
        }
    }
}
~~~

The class above has three data levels:

- BrokerCatalogProperties holds the list of services.
- ServiceEntry represents a service definition.
- PlanEntry represents a plan belonging to a service.

Getters and setters allow Spring Boot to bind properties following the JavaBean convention. `@ConfigurationProperties` specifies the prefix to read; `@Validated` and validation annotations help catch missing or blank data during application startup.

The example uses `jakarta.validation`, which suits Spring Boot 3. With Spring Boot 2, the project may require the `javax.validation` namespace and corresponding validation dependency versions. When using validation annotations, a validation implementation must be on the classpath, typically brought in via `spring-boot-starter-validation`.

### 5.1. Registering the configuration class

You can use `@ConfigurationPropertiesScan` on the application class:

~~~java
package com.example.broker;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class BrokerApplication {

    public static void main(String[] args) {
        SpringApplication.run(BrokerApplication.class, args);
    }
}
~~~

Or register it explicitly with `@EnableConfigurationProperties`:

~~~java
@Configuration
@EnableConfigurationProperties(BrokerCatalogProperties.class)
public class BrokerCatalogConfiguration {
}
~~~

Choose an approach that fits the project structure. If configuration properties scanning is already enabled, do not register the same class redundantly through multiple mechanisms.

## 6. Converting configuration into the framework's Catalog model

After binding, the application needs to convert `BrokerCatalogProperties` into the `Catalog`, `ServiceDefinition`, and `Plan` objects used by Spring Cloud Open Service Broker.

A `CatalogService` can read data from the configuration bean and build the catalog:

~~~java
package com.example.broker.catalog;

import java.util.List;
import java.util.stream.Collectors;

import org.springframework.stereotype.Service;
import org.springframework.cloud.servicebroker.model.catalog.Catalog;
import org.springframework.cloud.servicebroker.model.catalog.Plan;
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;
import org.springframework.cloud.servicebroker.service.CatalogService;

import reactor.core.publisher.Mono;

@Service
public class ConfiguredCatalogService implements CatalogService {

    private final BrokerCatalogProperties properties;

    public ConfiguredCatalogService(BrokerCatalogProperties properties) {
        this.properties = properties;
    }

    @Override
    public Mono<Catalog> getCatalog() {
        List<ServiceDefinition> definitions = properties.getServices()
                .stream()
                .map(this::toServiceDefinition)
                .collect(Collectors.toList());

        Catalog catalog = Catalog.builder()
                .serviceDefinitions(definitions)
                .build();

        return Mono.just(catalog);
    }

    private ServiceDefinition toServiceDefinition(
            BrokerCatalogProperties.ServiceEntry source) {

        List<Plan> plans = source.getPlans()
                .stream()
                .map(plan -> Plan.builder()
                        .id(plan.getId())
                        .name(plan.getName())
                        .description(plan.getDescription())
                        .build())
                .collect(Collectors.toList());

        return ServiceDefinition.builder()
                .id(source.getId())
                .name(source.getName())
                .description(source.getDescription())
                .bindable(source.isBindable())
                .planUpdateable(source.isPlanUpdateable())
                .plans(plans)
                .build();
    }
}
~~~

Exact imports and builder methods must match the Spring Cloud Open Service Broker version used by your project. The pattern above demonstrates how to wire configuration data to the `CatalogService` contract; when upgrading the framework, check the API models and methods of the version in use.

Roles of the components:

1. Spring Boot loads `application.yml` or `application.properties`.
2. The `ConfigurationProperties` binder creates `BrokerCatalogProperties`.
3. `ConfiguredCatalogService` reads the configuration data.
4. The adapter converts each `ServiceEntry` into a `ServiceDefinition` and each `PlanEntry` into a `Plan`.
5. `CatalogService` returns `Catalog` inside a `Mono`.
6. Spring Cloud Open Service Broker serves the catalog through the OSB endpoint.

Separating the conversion step into its own method makes testing and adding new catalog fields easier in the future. When metadata or tags need to be added, you can extend the configuration DTO and mapper without changing how Spring Boot reads files.

## 7. Synchronizing the catalog with lifecycle operations

A catalog that is valid JSON can still cause operational failures if it does not match the provision, update, or binding handlers.

For example, the catalog advertises a PostgreSQL service with ID A and a small plan with ID B. When the platform sends a provision request, the request contains these exact two IDs. The broker must recognize them and map them to the right provisioning logic.

Maintain consistency across the following relationships:

| Catalog declaration | Broker business logic must support |
|---|---|
| Service ID | Identifying the type of backing service to provision |
| Plan ID | Selecting the corresponding resource configuration |
| bindable = true | Being able to process binding creation requests for the service |
| plan-updateable = true | Being able to process plan updates per the contract |
| Service description | Accurately describing the functionality provided |
| Plan description | Accurately reflecting the plan's limits and characteristics |

If `bindable` is declared as true without binding logic, the platform may present an option the broker cannot complete. If `plan-updateable` is true but the update handler does not support plan switching, the platform may allow users to trigger a failing operation.

Therefore, every time a service or plan is added or edited in the configuration file, it must be reviewed alongside the related lifecycle operations. The catalog is not an independent marketing list; it describes the broker's real capabilities.

## 8. Managing the catalog by environment

A broker may run in development, staging, and production. Environments may advertise the same service with different plans or resource limits.

For example, `application-dev.yml` may advertise only the `small` plan, whereas `application-prod.yml` also advertises the `production` plan:

~~~yaml
# application-dev.yml
broker:
  catalog:
    services:
      - id: a3f7b20d-9f31-4e83-8b8a-8a3e5d7b1001
        name: postgresql
        description: PostgreSQL for development environments
        bindable: true
        plan-updateable: false
        plans:
          - id: b4a8c31e-0a42-4f94-9c9b-9b4f6e8c2001
            name: small
            description: Small plan for development
~~~

~~~yaml
# application-prod.yml
broker:
  catalog:
    services:
      - id: a3f7b20d-9f31-4e83-8b8a-8a3e5d7b1001
        name: postgresql
        description: PostgreSQL for production environments
        bindable: true
        plan-updateable: true
        plans:
          - id: b4a8c31e-0a42-4f94-9c9b-9b4f6e8c2001
            name: small
            description: Small plan
          - id: c5b9d42f-1b53-40a5-adac-ac507f9d3001
            name: production
            description: Production plan
~~~

This example keeps the service ID and the `small` plan ID consistent while adding a `production` plan in the production environment. In practice, having the same service ID expose different catalogs across environments must be intentionally governed. The platform and users must know which catalog belongs to which environment.

If using Spring Profiles, verify the active profile on each deployment. Never accidentally run the development profile in production, causing the platform to see only trial plans.

Environment variables can be used to override specific attributes, though for multi-level lists, managing the entire catalog via YAML profiles is usually easier to read. Another option is loading the catalog from a centralized configuration source or dedicated data store when dynamic governance is needed.

## 9. Static catalogs and dynamic catalogs

A static catalog is loaded from configuration files at application startup. This is the right choice when the list of services and plans changes infrequently, requires Git review, and deploys together with the application version.

Advantages of a static catalog:

- Easy to review changes via pull requests.
- Easy to control differences across environments.
- Configuration can be validated before deployment.
- Minimal dependency on external data systems while serving catalog requests.

A dynamic catalog is read from a database, configuration service, or dedicated management system. This approach fits when plans must be toggled on/off, the catalog is managed centrally, or data must change without re-releasing the application.

However, a dynamic catalog needs to solve additional concerns:

- Caching to avoid querying the data source excessively when the platform polls the catalog.
- Consistency when multiple replicas read the catalog concurrently.
- Validating data before publishing.
- Handling cases when the catalog source is temporarily unreachable.
- Compatibility policies for existing service instances when a plan is discontinued.

Whether static or dynamic, service and plan IDs already used by existing instances must be preserved or have a migration path. Removing a plan from the catalog does not make instances created from that plan automatically disappear. The broker must still process lifecycle requests for existing instances according to compatibility policies.

## 10. Verifying the catalog via the OSB endpoint

Once the application starts, the platform or operator can call the catalog endpoint to inspect the converted result.

Example:

~~~bash
curl -i \
  -H "X-Broker-API-Version: 2.14" \
  -u broker-user:broker-password \
  http://localhost:8080/v2/catalog
~~~

This request illustrates the default endpoint. If the application customizes the base path, replace `/v2` with the configured path. In real environments, use HTTPS and securely managed credentials.

A successful response must follow the OSB API catalog structure. Condensed example:

~~~json
{
  "services": [
    {
      "id": "a3f7b20d-9f31-4e83-8b8a-8a3e5d7b1001",
      "name": "postgresql",
      "description": "PostgreSQL database service",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "b4a8c31e-0a42-4f94-9c9b-9b4f6e8c2001",
          "name": "small",
          "description": "Small plan for development"
        }
      ]
    }
  ]
}
~~~

You can verify:

- Whether the response contains the `services` list.
- Whether every service has valid ID, name, description, and plans.
- Whether service and plan IDs are stable, unique, and formatted as required by the OSB API.
- Whether `bindable` and `plan_updateable` reflect actual handlers.
- That no sensitive fields or instance connection details appear in the catalog.
- That the catalog returns the exact contents of the active profile or configuration source.

Do not conclude the catalog is accurate solely because the application started up. Inspect the actual HTTP response and cross-check it against the expected configuration data.

## 11. Common errors when declaring a catalog

| Symptom | Possible cause | Resolution |
|---|---|---|
| Catalog has no services | Wrong configuration prefix or empty `services` list | Check `broker.catalog.services` and the loaded configuration source |
| Application fails on startup | Missing required ID, name, description, or plans | Add the missing data and check validation |
| Only the first service appears | Wrong list index or improper YAML indentation | Check list structure and indices in properties |
| Plans do not appear under the service | Plan indented at wrong level or mapper fails to convert list | Check `plans` structure and conversion method |
| Platform provision reports service does not exist | Service ID in request does not match catalog ID | Keep IDs stable and cross-check handlers |
| Platform reports plan does not exist | Plan ID in request is not recognized by the broker | Check plan ID in catalog and provision/update logic |
| Platform allows bind but broker fails | `bindable` declared true but binding handler is incomplete | Synchronize catalog with binding capabilities |
| Platform allows plan update but operation fails | `plan-updateable` declared true but broker lacks support | Advertise only implemented capabilities |
| Production environment sees development catalog | Wrong profile or configuration source selected | Check active profile and environment variables |
| Catalog differs across replicas | Instances running with different configurations | Synchronize configuration and roll out consistently |

When troubleshooting, trace the data flow step by step: YAML/properties file, configuration bean, mapper, `CatalogService`, catalog endpoint, and the response received by the platform. This pinpoints whether the error occurs at binding, conversion, or API publication.

## 12. Security and change governance

The catalog is public descriptive data exposed to authenticated platforms. It may contain service names, descriptions, plans, and metadata, but should never contain secrets of individual service instances.

Information such as usernames, passwords, tokens, JDBC URLs containing credentials, or internal administrative addresses must be issued through bindings and stored using appropriate protective mechanisms. Do not use the catalog to distribute shared connection details for all consumers.

Every catalog change should be evaluated for its impact on users and existing instances:

- Changing `description` usually affects only displayed text.
- Adding a new plan generally expands choices for users.
- Discontinuing a plan can affect new provision requests, while existing instances must still be managed.
- Changing service or plan IDs can break recognition of already created instances.
- Changing `bindable` or `plan-updateable` can alter the operations the platform permits.

Review catalog changes as part of product API changes. If the catalog is managed in Git, pull requests should clearly state which services or plans are added, modified, or discontinued, along with the rationale and compatibility plan.

## 13. Process for rolling out a new catalog

You can follow this sequence when adding a service or plan:

1. Identify the service to publish and the plans the organization can genuinely deliver.
2. Generate stable IDs for the service and each plan.
3. Declare the data in YAML or properties under the application's configuration namespace.
4. Bind the data using `@ConfigurationProperties` and enable validation.
5. Convert configuration DTOs into `Catalog`, `ServiceDefinition`, and `Plan` objects.
6. Provide `CatalogService` so the framework returns the catalog via the OSB endpoint.
7. Inspect the catalog response and cross-check it against the configuration file.
8. Confirm IDs are used consistently across provision, update, and related handlers.
9. Verify the catalog across each profile and deployment environment.
10. Release the change alongside plan documentation and compatibility policies.

## 14. Review checklist

- [ ] Catalog configuration namespace is chosen and documented.
- [ ] YAML or properties has the proper `services` and `plans` structure.
- [ ] Every service has valid ID, name, and description.
- [ ] Every plan has valid ID, name, and description.
- [ ] Service and plan IDs are stable and never reused for different services.
- [ ] Configuration is bound into a bean using `@ConfigurationProperties`.
- [ ] Configuration class is registered via scan or `EnableConfigurationProperties`.
- [ ] Validation catches missing required data.
- [ ] `CatalogService` converts configuration into the exact framework model.
- [ ] `bindable` and `plan-updateable` match actual capabilities.
- [ ] Lifecycle handlers accurately recognize service IDs and plan IDs.
- [ ] Profile and configuration source match the running environment.
- [ ] Catalog endpoint returns a valid response per the OSB API.
- [ ] Catalog contains no instance secrets or credentials.
- [ ] Review and compatibility processes exist when changing or retiring a plan.

Declaring the catalog via YAML or properties separates service descriptive data from lifecycle handling code. Spring Boot handles binding configuration into beans; `CatalogService` converts that bean into the catalog model published by Spring Cloud Open Service Broker. When designed properly, the platform always receives a stable list of services and plans accurately reflecting the operations the broker truly supports.
