# Application Initialization and Registering Business Spring Beans

A service broker using Spring Cloud Open Service Broker is typically deployed as a Spring Boot application. When the application starts, Spring creates the application context, loads configuration, initializes the framework's integration components, and registers the beans provided by the broker. These beans handle the catalog, service instance lifecycle, service bindings, and supporting business capabilities such as persisting state, calling infrastructure providers, or dispatching background jobs.

Initializing the application is therefore more than writing a `main` method. You must organize packages so component scanning discovers your classes, declare compatible dependencies, supply environment configuration, and register the exact implementations required by the framework. When these parts are clearly separated, the application can start reliably, be tested independently, and extend individual business capabilities without complicating the OSB API transport layer.

## 1. Startup Flow of a Spring Boot Broker

At a high level, the startup sequence proceeds as follows:

1. The JVM invokes the `main` method of the application class.
2. `SpringApplication.run(...)` creates and starts the Spring application context.
3. Spring Boot loads configuration, processes auto-configuration, and performs component scanning starting from the application class's package.
4. Beans declared via annotations such as `@Component`, `@Service`, `@Repository`, `@Configuration`, or `@Bean` methods are discovered and registered.
5. Spring resolves dependencies via constructors, instantiates beans in dependency order, and runs lifecycle initialization steps.
6. Spring Cloud Open Service Broker components wire up with the service beans provided by the broker to handle OSB API requests.
7. The application finishes starting up and becomes ready to accept requests according to server, security, and readiness configurations.

The diagram below illustrates the relationship between the bootstrap class, configuration, business beans, and the framework:

```mermaid
flowchart TD
    M[main] --> S[SpringApplication.run]
    S --> C[Spring application context]
    C --> A[Spring Boot auto-configuration]
    C --> P[Component scan and @Bean]
    P --> B1[CatalogService bean]
    P --> B2[ServiceInstanceService bean]
    P --> B3[ServiceInstanceBindingService bean]
    P --> D[Repository, provider client, worker]
    B1 --> F[Spring Cloud Open Service Broker]
    B2 --> F
    B3 --> F
    D --> B2
    D --> B3
    F --> H[OSB API endpoints ready]
```

The framework handles the protocol integration layer and provides extension points. Spring manages object lifecycles and dependencies. The broker application provides the beans implementing concrete business logic. All three parts must be configured properly for endpoints to function.

## 2. Declaring Dependencies and the Application Entry Point

### 2.1 Adding the Spring Cloud Open Service Broker Dependency

The application needs Spring Boot and the Spring Cloud Open Service Broker dependency. With Maven, the starter dependency is typically declared as follows; the exact version should come from a Spring Cloud release train compatible with your project's Spring Boot version:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-open-service-broker</artifactId>
</dependency>
```

If the project manages versions using a Spring Cloud BOM, import the appropriate BOM in `dependencyManagement` and avoid setting an incompatible broker library version manually. Never mix arbitrary versions of Spring Boot, Spring Framework, and Spring Cloud, as this can cause classpath errors, auto-configuration failures, or application context startup failures.

The starter puts the required integration components onto the classpath. However, the dependency does not define your catalog or provisioning policies by itself. The application must still supply the business implementations the broker needs. When upgrading the library, check the release notes and interface signatures for the version in use, especially for synchronous vs. reactive APIs.

### 2.2 Creating the Application Class

The class annotated with `@SpringBootApplication` is typically placed in the broker's root package so component scanning covers all sub-packages.

```java
package com.example.broker;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ServiceBrokerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ServiceBrokerApplication.class, args);
    }
}
```

`@SpringBootApplication` combines application configuration, auto-configuration, and component scanning. Placing this class in `com.example.broker` enables Spring to discover classes in `com.example.broker.catalog`, `com.example.broker.instance`, `com.example.broker.binding`, `com.example.broker.persistence`, and other sub-packages.

If the application class is placed too deep, beans outside the scanned package tree may not be discovered. When you need to scan another package, you can configure `scanBasePackages`, but reconsider your package structure before widening the scan scope too broadly. Scanning unintended packages can pull unrelated beans into the context or cause bean conflicts.

## 3. Categorizing the Beans Needed in a Broker

Not every Java class needs to be registered directly with Spring. Group beans by responsibility to keep processing flows clear and easy to test.

| Bean Group | Role | Common Registration |
|---|---|---|
| Catalog | Provides the list of services and plans | `@Service` implementing `CatalogService` |
| Service instance | Handles provision, update, deprovision, and status queries | `@Service` implementing `ServiceInstanceService` |
| Service binding | Handles bind and unbind | `@Service` implementing `ServiceInstanceBindingService` when the service supports binding |
| Application service / use case | Executes business rules independent of protocol | `@Service` |
| Repository | Reads and writes instances, bindings, operations | `@Repository` or Spring Data-generated bean |
| Provider client / adapter | Calls APIs of databases, storage, networks, or other platforms | `@Component` or `@Bean` |
| Worker / publisher / listener | Executes or coordinates asynchronous jobs | `@Component`, `@Service`, or dedicated listener configuration |
| Configuration | Declares clients, serializers, policies, or shared beans | `@Configuration` and `@Bean` |

Framework interfaces serve as the bridge to the OSB API. Application services hold domain rules. Repositories and provider adapters handle infrastructure integration. This separation lets a use case be invoked from an OSB API handler, a background job, or an admin tool without duplicating logic.

## 4. Registering the Catalog Bean

The catalog describes the services and plans advertised by the broker. The framework requires a bean providing the catalog so the corresponding endpoint can respond to the platform. You can use `@Service` for the implementation:

```java
package com.example.broker.catalog;

import org.springframework.stereotype.Service;
import org.springframework.cloud.servicebroker.model.catalog.Catalog;
import org.springframework.cloud.servicebroker.service.CatalogService;

@Service
public class BrokerCatalogService implements CatalogService {

    private final CatalogFactory catalogFactory;

    public BrokerCatalogService(CatalogFactory catalogFactory) {
        this.catalogFactory = catalogFactory;
    }

    @Override
    public Catalog getCatalog() {
        return catalogFactory.createCatalog();
    }
}
```

`CatalogFactory` is an application component responsible for constructing the catalog object from managed configuration or a data source. Constructing `Catalog`, `ServiceDefinition`, and `Plan` must follow the builders and models of your library version. The example above focuses on how Spring discovers the bean and injects the factory rather than locking down builder details across versions.

The catalog should be validated at startup or in tests to catch issues early, such as duplicate service IDs, plans missing identifiers, invalid plans, or `bindable` declarations mismatching the implementation. If the catalog changes infrequently, it can be constructed once and reused rather than rebuilt from a data source on every request.

## 5. Registering the Service Instance Lifecycle Bean

A service instance represents a resource the platform has asked the broker to manage. Common operations include creating an instance, reading instance details, updating, deprovisioning, and querying operation status. The bean handling these operations should act as an adapter between OSB API request models and application use cases.

An illustrative structure:

```java
package com.example.broker.instance;

import org.springframework.stereotype.Service;
import org.springframework.cloud.servicebroker.service.ServiceInstanceService;

@Service
public class BrokerServiceInstanceService implements ServiceInstanceService {

    private final ProvisionInstanceUseCase provisionInstance;
    private final UpdateInstanceUseCase updateInstance;
    private final DeleteInstanceUseCase deleteInstance;
    private final InstanceQueryService instanceQuery;

    public BrokerServiceInstanceService(
            ProvisionInstanceUseCase provisionInstance,
            UpdateInstanceUseCase updateInstance,
            DeleteInstanceUseCase deleteInstance,
            InstanceQueryService instanceQuery) {
        this.provisionInstance = provisionInstance;
        this.updateInstance = updateInstance;
        this.deleteInstance = deleteInstance;
        this.instanceQuery = instanceQuery;
    }

    // Implement ServiceInstanceService methods according to the library version.
    // Each method converts the OSB request into a command and calls the matching use case.
}
```

This snippet demonstrates bean organization; method implementations are omitted because return types and signatures can vary across library versions, especially when using reactive APIs. In a real implementation, the class must implement all methods required by the interface of the dependency in use.

Avoid placing all resource provisioning rules inside this adapter bean. For instance, `ProvisionInstanceUseCase` can validate the service and plan, check quotas, record the instance in the `provisioning` state, and submit a job to a worker. The `BrokerServiceInstanceService` bean only translates requests and results between the framework and the use cases.

## 6. Registering the Service Binding Bean

If a service supports binding, the broker needs an implementation handling the binding lifecycle. This bean coordinates with use cases to generate credentials, assign access permissions, persist necessary binding details, and revoke permissions on unbind.

```java
package com.example.broker.binding;

import org.springframework.stereotype.Service;
import org.springframework.cloud.servicebroker.service.ServiceInstanceBindingService;

@Service
public class BrokerServiceInstanceBindingService
        implements ServiceInstanceBindingService {

    private final CreateBindingUseCase createBinding;
    private final DeleteBindingUseCase deleteBinding;

    public BrokerServiceInstanceBindingService(
            CreateBindingUseCase createBinding,
            DeleteBindingUseCase deleteBinding) {
        this.createBinding = createBinding;
        this.deleteBinding = deleteBinding;
    }

    // Implement bind/unbind methods according to the library version.
}
```

The binding bean should only be registered when the broker actually supports the binding behavior advertised in the catalog. If the catalog declares a service as bindable while the application lacks the corresponding handler, the platform may invoke an operation the broker cannot process. Conversely, if a service does not support binding, the catalog and endpoint behavior must stay consistent with that constraint.

Credentials must be generated and stored according to security policies. Never include secrets in logs or exception messages. If credentials must be stored to return them on idempotent retry requests, use an appropriate store and restrict who can read that data.

## 7. Registering Business Dependencies with Constructor Injection

Spring manages beans and supplies dependencies automatically through constructors. This is the preferred approach for required components because an object cannot be validly constructed if a dependency is missing.

```java
@Service
public class ProvisionInstanceUseCase {

    private final PlanRegistry planRegistry;
    private final InstanceRepository instanceRepository;
    private final ProviderProvisioner providerProvisioner;

    public ProvisionInstanceUseCase(
            PlanRegistry planRegistry,
            InstanceRepository instanceRepository,
            ProviderProvisioner providerProvisioner) {
        this.planRegistry = planRegistry;
        this.instanceRepository = instanceRepository;
        this.providerProvisioner = providerProvisioner;
    }

    public ProvisionResult execute(ProvisionCommand command) {
        ServicePlan plan = planRegistry.require(command.planId());
        // Check policies, persist state, and orchestrate provisioning.
        return providerProvisioner.provision(command, plan, instanceRepository);
    }
}
```

Components such as `PlanRegistry`, `InstanceRepository`, and `ProviderProvisioner` must also be beans that Spring can find or that are supplied via configuration. If a dependency is not registered, the application usually fails immediately when creating the application context with a missing bean error.

Constructor injection offers several practical advantages:

- Makes a class's required dependencies explicit.
- Allows fields to be declared `final`, preventing unintended state mutation.
- Enables unit tests to instantiate objects with mock dependencies without starting Spring.
- Helps Spring detect missing dependencies or circular dependencies between beans early.

Avoid field injection because it hides dependencies and makes unit testing harder to control. Also avoid calling `new` manually for repositories, provider clients, or use cases that Spring should manage; doing so bypasses dependency injection, transaction proxies, configuration, and Spring lifecycle mechanisms.

## 8. Using `@Configuration` and `@Bean` for Components Requiring Explicit Instantiation

Not every dependency can be annotated directly on the class. For HTTP clients, provider SDKs, or objects requiring configuration parameters, declare beans inside a `@Configuration` class.

```java
package com.example.broker.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProviderConfiguration {

    @Bean
    ProviderClient providerClient(ProviderProperties properties) {
        return ProviderClient.builder()
                .endpoint(properties.endpoint())
                .connectTimeout(properties.connectTimeout())
                .readTimeout(properties.readTimeout())
                .build();
    }

    @Bean
    ProviderProvisioner providerProvisioner(
            ProviderClient providerClient) {
        return new ProviderProvisioner(providerClient);
    }
}
```

`ProviderClient`, `ProviderProperties`, and the builder in this example are illustrative application types. In a real project, replace them with the client and configuration of the provider being integrated. Spring invokes the `@Bean` methods, manages the returned objects, and injects them into dependent beans.

Use `@Configuration` when object construction involves logic or combines multiple configuration settings. Use `@Component` or `@Service` when a class is an application component that can be discovered directly by component scanning. Do not register the same implementation via both a stereotype annotation and a `@Bean` method if that creates two duplicate beans for the same role.

## 9. Managing Environment-Specific Configuration

Values such as provider endpoints, timeouts, resource limits, queue names, and operating modes belong in configuration rather than hard-coded in business classes. You can group configuration with `@ConfigurationProperties`:

```java
package com.example.broker.config;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "broker.provider")
public record ProviderProperties(
        String endpoint,
        Duration connectTimeout,
        Duration readTimeout) {
}
```

Register configuration properties via `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(ProviderProperties.class)` on a configuration class. Then you can specify values in `application.yml`:

```yaml
spring:
  application:
    name: service-broker

server:
  port: 8080

broker:
  provider:
    endpoint: ${PROVIDER_ENDPOINT}
    connect-timeout: 3s
    read-timeout: 15s
```

The example uses an environment variable for the endpoint so the same artifact can run across environments. Tokens, passwords, and private keys must likewise come from a secret manager or the deployment platform's secret management mechanism; never commit secrets to the repository or place default secret values in configuration files.

You can use profiles such as `application-local.yml`, `application-test.yml`, and `application-prod.yml` to adjust endpoints, logging, or adapters appropriately. Profiles should not hide required dependencies: the production application must still have complete configuration to start and pass readiness checks.

## 10. Package Organization and Avoiding Bean Registration Errors

An initial package structure might look like this:

```text
com.example.broker
├── ServiceBrokerApplication.java
├── config
│   ├── ProviderConfiguration.java
│   └── ProviderProperties.java
├── catalog
│   ├── BrokerCatalogService.java
│   └── CatalogFactory.java
├── instance
│   ├── BrokerServiceInstanceService.java
│   ├── ProvisionInstanceUseCase.java
│   └── DeleteInstanceUseCase.java
├── binding
│   ├── BrokerServiceInstanceBindingService.java
│   └── CreateBindingUseCase.java
├── domain
│   ├── ServicePlan.java
│   └── OperationState.java
├── persistence
│   └── InstanceRepository.java
└── provider
    ├── ProviderClient.java
    └── ProviderProvisioner.java
```

Packages under the root package are discovered by default component scanning. With this structure, the OSB API integration layer in `catalog`, `instance`, and `binding` depends on use cases; use cases depend on persistence and provider abstractions. The domain layer does not need to depend on Spring MVC or OSB API JSON models.

Common bean registration mistakes:

- **Bean not found:** the class lies outside component scan scope, lacks an annotation, or a `@Bean` method was forgotten.
- **Multiple beans of the same type:** two implementations are scanned simultaneously or a class is registered twice via both an annotation and a `@Bean`. When multiple implementations are intentional, disambiguate with `@Qualifier` or an appropriate selection mechanism.
- **Circular dependency:** bean A requires B while B requires A. Extract shared responsibilities into a third service or adjust dependency direction.
- **Side effects during initialization:** a constructor calls a resource creation API, starts a long-running job, or performs non-idempotent actions. Constructors should primarily store dependencies; business actions must execute when a use case is called.
- **Missing configuration:** an endpoint or credential is absent in the deployment environment. Use validation on configuration properties to fail fast with clear messages at startup.
- **Wrong interface signature:** code was written against an example from another library version. Compile against your exact dependency and implement every method required by the active version.

Do not use `@Lazy` or `@Primary` solely to mask a bean design flaw. They are useful when intentional, but they are no substitute for clearly defining component responsibilities and dependencies.

## 11. Initializing Workers and Asynchronous Components

If the broker supports long-running provision or update operations, the application may need workers or message listeners to execute background jobs. A worker is also a Spring bean and should receive repositories, provider adapters, transaction managers, and other dependencies via constructor injection.

```java
@Component
public class ProvisioningWorker {

    private final OperationRepository operationRepository;
    private final ProviderProvisioner providerProvisioner;

    public ProvisioningWorker(
            OperationRepository operationRepository,
            ProviderProvisioner providerProvisioner) {
        this.operationRepository = operationRepository;
        this.providerProvisioner = providerProvisioner;
    }

    public void process(ProvisioningJob job) {
        // Read the operation, provision or reconcile the resource,
        // then persist the succeeded or failed state.
    }
}
```

This snippet only illustrates how to register a worker. The mechanism invoking `process` can be a message listener, scheduler, or executor depending on the architecture. Explicitly configure concurrency, retries, backoff, dead-letter handling, and graceful shutdown. Avoid starting an infinite loop inside a constructor or `@PostConstruct`.

Persisting operation state and publishing messages must be coordinated so you do not end up with a committed record whose message was never sent. For systems requiring high reliability, consider a transactional outbox or equivalent mechanism. Workers must handle message redelivery idempotently because queues can redeliver a message after timeouts or connection drops.

## 12. Security and Readiness During Initialization

Registering handler beans does not automatically secure the broker. The application must configure authentication and authorization suitable for the platform calling the OSB API, restrict management endpoints, enable TLS where appropriate, and manage secrets safely. If using Spring Security, filter chain configuration must match the broker endpoints and the deployment environment's authentication policy.

Do not expose sensitive management or actuator endpoints publicly just because they are enabled in development. Publish only necessary health indicators; readiness should reflect essential dependencies needed for the broker to accept requests, such as the state database or required provider connectivity. A temporarily unavailable provider might impact provisioning without necessarily stopping all catalog read endpoints, so health policies should reflect real operational goals.

Startup checks can verify required configuration, database schema, and minimal connectivity. They should have timeouts and clear error messages. Never perform real resource provisioning or create real credentials merely to test the application context.

## 13. Verifying Initialization and Bean Registration

You can verify across multiple layers:

1. **Compilation:** confirm dependencies and implementations match the selected Spring Cloud Open Service Broker version.
2. **Unit tests:** test use cases with mocked repositories and providers without booting the full Spring context.
3. **Context tests:** use `@SpringBootTest` to verify the application context starts and required beans are registered.
4. **Catalog verification:** invoke the catalog bean and verify service IDs, plan IDs, `bindable` flags, and advertised capabilities.
5. **Integration tests:** call OSB API endpoints with sample requests to confirm the framework routes to the right handlers and responds per contract.
6. **Environment checks:** verify configuration, secrets, security, readiness, and workers in the intended deployment profile.

Example verifying the presence of business beans:

```java
@SpringBootTest
class BrokerApplicationContextTest {

    @Autowired
    ApplicationContext context;

    @Test
    void registersBrokerServices() {
        assertThat(context.getBeansOfType(CatalogService.class))
                .hasSize(1);
        assertThat(context.getBeansOfType(ServiceInstanceService.class))
                .hasSize(1);
    }
}
```

The example above assumes the broker has exactly one implementation per checked interface and uses AssertJ. If your architecture intentionally has multiple catalogs or multiple implementations, adjust assertions to match your actual setup. You can also verify the binding bean when services advertise binding support.

A passing context test does not prove that provisioning works against a real provider. It only confirms that the application can build its context and register its beans. Separate integration tests are needed to verify provider calls, state persistence, idempotent retries, and resource cleanup.

## 14. Recommended Implementation Sequence

When starting a new broker, you can follow this sequence:

1. Choose compatible Spring Boot and Spring Cloud versions, then declare the Open Service Broker starter and matching BOM.
2. Create the `@SpringBootApplication` class in the root package and verify component scanning.
3. Define typed configuration for endpoints, timeouts, quotas, and environment parameters; keep secrets out of source code.
4. Register the catalog bean and verify the generated catalog is valid.
5. Register the service instance bean, then separate provision, update, deprovision, and query use cases into dedicated components.
6. If services support binding, register the binding bean and implement credential issuance and revocation.
7. Register repositories, provider adapters, workers, and required dependencies via constructor injection or `@Bean`.
8. Configure security, health/readiness, and logging appropriately for the environment.
9. Write context tests and integration tests to verify the framework invokes your business beans correctly.

Once the application starts successfully, the Spring application context has created the necessary components and the framework can invoke the handler beans registered by the broker. From this foundation, the development team can implement each provisioning, update, binding, and deprovisioning flow in depth while keeping the OSB API integration layer clean and testable.
