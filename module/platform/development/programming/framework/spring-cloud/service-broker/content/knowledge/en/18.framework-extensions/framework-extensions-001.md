# Replacing Default Spring Beans and Auto-configuration Conditions

Spring Cloud Open Service Broker provides controllers, request/response models, and configuration beans so applications can quickly implement the Open Service Broker API (OSB API). The framework also creates several default beans when the application does not provide its own implementations. When a service broker needs to read the catalog from a database, connect to different providers per environment, or manage bindings according to custom business logic, the application can replace the default beans with its own Spring beans.

This replacement relies on Spring Boot's auto-configuration mechanism. Auto-configuration inspects the classpath, existing beans, and properties to decide which configurations are activated. A custom bean of the right type usually causes the corresponding default configuration to back off thanks to `@ConditionalOnMissingBean`.

It is important to understand which beans the framework provides, which beans the application must implement itself, and which extension points can be added without replacing an entire registry or controller.

## 1. Spring Cloud Open Service Broker Auto-configuration

Spring Cloud Open Service Broker is activated in a Spring Boot application when the starter and a suitable web starter are present. The library supports both Spring MVC and Spring WebFlux; the `spring-cloud-starter-open-service-broker` dependency does not transitively pull in `spring-boot-starter-web` or `spring-boot-starter-webflux`.

Example Gradle dependencies:

```groovy
dependencies {
    implementation "org.springframework.cloud:spring-cloud-starter-open-service-broker:4.4.1"
    implementation "org.springframework.boot:spring-boot-starter-webflux"
}
```

If the application uses Spring MVC, replace `spring-boot-starter-webflux` with `spring-boot-starter-web`. There is no need to add both web stacks at the same time unless the application has a specific integration requirement and you have verified the corresponding configuration.

The application starts through standard Spring Boot configuration:

```java
@SpringBootApplication
public class ServiceBrokerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ServiceBrokerApplication.class, args);
    }
}
```

The framework's auto-configuration registers the required components for the broker API. Depending on the selected web stack, the framework configures controllers for the catalog, service instances, and service bindings. The application provides service beans so the controllers can delegate OSB requests to the corresponding business logic.

## 2. Which Default Beans Are Provided?

In Spring Cloud Open Service Broker 4.4.1, `ServiceBrokerAutoConfiguration` includes two notable business implementation beans:

| Default bean | Creation condition | Purpose |
|---|---|---|
| `CatalogService` via `BeanCatalogService` | A `Catalog` bean exists and no `CatalogService` bean exists | Serves a static catalog from a `Catalog` bean |
| `NonBindableServiceInstanceBindingService` | No `ServiceInstanceBindingService` bean exists | Provides a default implementation for brokers that do not support bindable services |

The corresponding methods are annotated with `@ConditionalOnMissingBean`. This allows the application to replace them with beans sharing the same contract.

In addition, the framework has dedicated auto-configurations for:

- Spring MVC or Spring WebFlux controllers.
- OSB API version verification.
- Event flow registries for create, update, delete, and polling operations.
- Translating broker exceptions into OSB-compliant HTTP responses.

Not every bean in the application context is meant to be replaced. Framework controllers and models should generally be kept; customizable business logic is implemented through service interfaces and event flows.

## 3. Distinguishing Framework-Provided Beans from Application-Required Beans

Do not confuse `ServiceInstanceService` with `CatalogService` or the default binding service.

| Contract | How does the framework handle it? | When must the application provide its own? |
|---|---|---|
| `CatalogService` | Can create `BeanCatalogService` if a `Catalog` bean is present | When the catalog must be loaded dynamically from a database, tenant, or external source; or when ETag/HTTP response control is needed |
| `ServiceInstanceService` | No default business bean on behalf of the application; a missing bean causes a startup failure | The broker must provide an implementation for the instance lifecycle |
| `ServiceInstanceBindingService` | Provides `NonBindableServiceInstanceBindingService` if the application has not supplied one | When the catalog has services/plans that support binding |
| Event flow registry | Auto-configuration creates default registries | Usually you only need to provide flow beans or register flows into an existing registry |
| Web controllers | MVC/WebFlux auto-configuration creates the controllers | Usually there is no need to write custom OSB controllers |

`ServiceInstanceService` is a required component of a broker that manages service instances. Create and delete operations must be implemented. Methods such as update, fetch instance, or get last operation only require corresponding business implementations when the catalog and broker behavior advertise those capabilities. For example, if a plan allows updates (`plan_updateable=true`), the broker must handle updates; if the broker returns async responses, it must support polling last operation; if it advertises `instances_retrievable=true`, it must support fetching instances.

For bindings, if any plan allows binding (`bindable=true`), the broker needs an appropriate `ServiceInstanceBindingService` implementation. The default `NonBindableServiceInstanceBindingService` bean is intended for brokers that do not advertise bindable services.

## 4. How `@ConditionalOnMissingBean` Enables Bean Replacement

Spring Boot commonly places `@ConditionalOnMissingBean` on `@Bean` methods inside auto-configuration classes. The default configuration is applied only when the application context does not yet contain a bean of the checked type.

Simplified example:

```java
@Configuration(proxyBeanMethods = false)
class ExampleAutoConfiguration {

    @Bean
    @ConditionalOnMissingBean(CatalogService.class)
    CatalogService defaultCatalogService(Catalog catalog) {
        return new BeanCatalogService(catalog);
    }
}
```

If the application already provides a `CatalogService` bean, `defaultCatalogService()` does not create an additional default bean. If none exists, Spring creates the default bean from `Catalog`.

In the actual library, `ServiceBrokerAutoConfiguration` contains the corresponding methods:

```java
@Bean
@ConditionalOnMissingBean(CatalogService.class)
public CatalogService beanCatalogService(
        @Autowired(required = false) Catalog catalog) {
    return new BeanCatalogService(catalog);
}

@Bean
@ConditionalOnMissingBean(ServiceInstanceBindingService.class)
public ServiceInstanceBindingService nonBindableServiceInstanceBindingService() {
    return new NonBindableServiceInstanceBindingService();
}
```

The snippet above illustrates the conditions and bean types of the 4.4.1 API. Applications typically do not need to copy this configuration; simply register a custom bean implementing the matching interface.

### 4.1. Why Does the Return Type of `@Bean` Matter?

The `@ConditionalOnMissingBean` condition needs to know the bean type to decide whether to create the default bean. When writing your own auto-configuration, declare a concrete return type matching the contract that other components will inject.

Example:

```java
@Bean
@ConditionalOnMissingBean(ProviderResourceClient.class)
ProviderResourceClient providerResourceClient() {
    return new DefaultProviderResourceClient();
}
```

Declaring the return type as `ProviderResourceClient` helps both the condition and other beans recognize the right abstraction. If it only returned `Object`, Spring would struggle to evaluate the condition against the intended type during bean definition processing.

### 4.2. Configuration Processing Order

`@ConditionalOnMissingBean` evaluates the bean definitions that have already been processed at the time the condition runs. Spring Boot recommends using bean conditions inside auto-configuration classes because auto-configurations are processed after user-declared bean definitions.

Do not place order-dependent bean conditions arbitrarily in regular component configuration classes and expect the same behavior as auto-configuration. When writing your own starter, use `@AutoConfiguration` and Spring Boot's auto-configuration import mechanism.

## 5. Providing a `Catalog` Bean to Use the Default Implementation

If the catalog is stable and can be built in Java or via externalized configuration, the application only needs to provide a `Catalog` bean. The framework automatically creates the default `CatalogService` to serve the `/v2/catalog` endpoint.

Example:

```java
@Configuration(proxyBeanMethods = false)
public class BrokerCatalogConfiguration {

    @Bean
    Catalog catalog() {
        Plan standard = Plan.builder()
                .id("postgres-standard")
                .name("standard")
                .description("PostgreSQL for standard workloads")
                .free(false)
                .build();

        ServiceDefinition postgres = ServiceDefinition.builder()
                .id("postgresql")
                .name("PostgreSQL")
                .description("Managed PostgreSQL database")
                .bindable(true)
                .plans(standard)
                .build();

        return Catalog.builder()
                .serviceDefinitions(postgres)
                .build();
    }
}
```

Initialization flow:

```mermaid
flowchart TD
    APP[Application context]
    CAT[Catalog bean]
    COND{CatalogService already exists?}
    DEFAULT[BeanCatalogService]
    CUSTOM[Custom CatalogService]
    CTRL[Catalog controller]
    API[GET /v2/catalog]

    APP --> CAT
    APP --> COND
    COND -->|No| DEFAULT
    COND -->|Yes| CUSTOM
    DEFAULT --> CTRL
    CUSTOM --> CTRL
    CTRL --> API
```

A `Catalog` bean is suitable when the catalog is built once from configuration. If the catalog varies by tenant, region, account, or external data, consider implementing a custom `CatalogService`.

Instead of building `Catalog` in Java, you can declare the catalog through externalized configuration:

```yaml
spring:
  cloud:
    openservicebroker:
      catalog:
        services:
          - id: postgresql
            name: PostgreSQL
            description: Managed PostgreSQL database
            bindable: true
            plans:
              - id: postgres-standard
                name: standard
                description: PostgreSQL for standard workloads
                free: false
```

`CatalogPropertiesMinimalConfiguration` converts catalog properties into a `Catalog` bean. Afterwards, `ServiceBrokerAutoConfiguration` can create `BeanCatalogService` if the application has not provided its own `CatalogService`.

## 6. Replacing the Default `CatalogService`

`CatalogService` is the interface that the controller uses to retrieve the catalog. If the application supplies a bean of this interface, the default `BeanCatalogService` will not be created due to the `@ConditionalOnMissingBean(CatalogService.class)` condition.

Example of registering an implementation that reads the catalog from a repository:

```java
@Configuration(proxyBeanMethods = false)
public class DynamicCatalogConfiguration {

    @Bean
    CatalogService catalogService(CatalogRepository repository) {
        return new RepositoryCatalogService(repository);
    }
}
```

`RepositoryCatalogService` is an application-defined class implementing `CatalogService`. An implementation typically needs to provide:

- `getCatalog()` to return the current catalog.
- `getServiceDefinition(serviceId)` to look up a service definition.
- `getResponseEntityCatalog(httpHeaders)` when ETag, caching, or HTTP response control for the catalog is needed.

Skeleton example:

```java
@Service
public class RepositoryCatalogService implements CatalogService {

    private final CatalogRepository repository;

    public RepositoryCatalogService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Override
    public Mono<Catalog> getCatalog() {
        return repository.loadCatalog();
    }

    @Override
    public Mono<ServiceDefinition> getServiceDefinition(String serviceId) {
        return repository.findServiceDefinition(serviceId);
    }

    @Override
    public Mono<ResponseEntity<Catalog>> getResponseEntityCatalog(
            HttpHeaders headers) {
        return repository.loadCatalog()
                .map(catalog -> ResponseEntity.ok(catalog));
    }
}
```

`CatalogRepository` is an example abstraction. To support effective caching, a real implementation can compute an ETag from the catalog version or checksum and return `304 Not Modified` when `If-None-Match` matches. Do not ignore HTTP semantics if the catalog is large or the platform refreshes it frequently.

There is no need to also declare a `Catalog` bean if a custom `CatalogService` is already responsible for supplying the catalog. A `Catalog` bean may still exist for another purpose, but it is not the controller's data source once a custom `CatalogService` has been selected.

## 7. Replacing the Default `ServiceInstanceBindingService`

When the catalog has no bindable plans, the framework provides `NonBindableServiceInstanceBindingService`. This bean indicates that the broker does not support creating or deleting bindings. If the application advertises bindable plans, it must provide its own implementation.

Example:

```java
@Configuration(proxyBeanMethods = false)
public class BindingConfiguration {

    @Bean
    ServiceInstanceBindingService serviceInstanceBindingService(
            BindingUseCase bindingUseCase) {
        return new PostgreSqlBindingService(bindingUseCase);
    }
}
```

`PostgreSqlBindingService` is an application-built implementation. It must handle the operations matching the advertised capabilities, such as creating bindings and deleting bindings. If the broker supports asynchronous binding, it must provide `getLastOperation()` for platform polling; if the catalog declares `bindings_retrievable=true`, it must support `getServiceInstanceBinding()`.

When a custom bean is present, the default `NonBindableServiceInstanceBindingService` automatically backs off. There is no need to enable bean overriding by name to replace the default implementation.

### 7.1. Do Not Mistakenly Replace `ServiceInstanceService`

`ServiceInstanceService` is the service interface for provision, update, deprovision, fetch, and polling operations. The framework requires the application to provide this bean; a missing bean triggers `ServiceInstanceServiceBeanDoesNotExistException` during startup.

Example:

```java
@Service
public class PostgreSqlInstanceService implements ServiceInstanceService {

    private final InstanceLifecycleUseCase lifecycle;

    public PostgreSqlInstanceService(InstanceLifecycleUseCase lifecycle) {
        this.lifecycle = lifecycle;
    }

    @Override
    public Mono<CreateServiceInstanceResponse> createServiceInstance(
            CreateServiceInstanceRequest request) {
        return lifecycle.provision(request);
    }

    @Override
    public Mono<DeleteServiceInstanceResponse> deleteServiceInstance(
            DeleteServiceInstanceRequest request) {
        return lifecycle.deprovision(request);
    }
}
```

This is a simplified skeleton; `InstanceLifecycleUseCase` and response mapping belong to the application. The remaining methods must be overridden when required by the catalog or operation mode. You cannot simply declare a `ServiceInstanceBindingService` bean and expect it to replace the service that manages instances.

## 8. Extending with Event Flows Instead of Replacing the Entire Service

Not every customization requires replacing a service bean. Spring Cloud Open Service Broker has event flow registries for the initialization, completion, and error phases of an operation.

For example, suppose an application wants to record audit logs before and after provisioning while keeping the existing `ServiceInstanceService`. You can declare flow beans:

```java
@Configuration(proxyBeanMethods = false)
public class ProvisionAuditConfiguration {

    @Bean
    CreateServiceInstanceInitializationFlow provisionAuditStart(AuditService audit) {
        return request -> audit.recordStarted(
                request.getServiceInstanceId(), request.getServiceDefinitionId());
    }

    @Bean
    CreateServiceInstanceCompletionFlow provisionAuditComplete(AuditService audit) {
        return (request, response) -> audit.recordCompleted(
                request.getServiceInstanceId(), response.isAsync());
    }

    @Bean
    CreateServiceInstanceErrorFlow provisionAuditError(AuditService audit) {
        return (request, error) -> audit.recordFailed(
                request.getServiceInstanceId(), error.getClass().getSimpleName());
    }
}
```

The lambdas illustrate the functional interfaces; `AuditService` is an application-provided service. Flow beans are detected by the framework and added to their corresponding registries.

### 8.1. Registering Flows via an Existing Registry

The application can also inject the default registry and add flows during initialization. The `addInitializationFlow()`, `addCompletionFlow()`, and `addErrorFlow()` methods return `Mono<Void>`, so the result must be subscribed to or composed for registration to take effect. Example using `ApplicationRunner` to register once on application startup:

```java
@Configuration(proxyBeanMethods = false)
public class ProvisionFlowRegistrar {

    @Bean
    ApplicationRunner registerProvisionFlow(
            CreateServiceInstanceEventFlowRegistry registry,
            AuditService audit) {

        return args -> registry.addInitializationFlow(request ->
                audit.recordStarted(request.getServiceInstanceId(),
                        request.getServiceDefinitionId()))
                .block();
    }
}
```

`ApplicationRunner` executes during startup, so the example waits for the `Mono` to complete at registration time. Do not call `.block()` inside an HTTP request thread or a reactive request pipeline. The registry is already supplied by auto-configuration. Adding a flow to the registry extends behavior; it does not replace the service bean that handles business logic. If you only need to register flows, declaring flow interfaces as `@Bean` definitions as shown in the previous section is usually simpler.

### 8.2. Be Careful When Declaring a Custom `EventFlowRegistry`

If the application declares a new bean of a registry type, that bean can cause the default auto-configured registry to back off. In that case, the application becomes responsible for creating a complete registry with all desired initialization, completion, and error flows.

Therefore:

- If you only need to add an audit or metrics step, prefer declaring flow beans or injecting the existing registry.
- Only create a new registry bean when you genuinely need control over the entire list of flows.
- When replacing a registry yourself, verify all create/update/delete and async polling operations, for both instances and bindings.
- Do not assume other flow beans will still be wired automatically if the default registry has been replaced.

## 9. Common Auto-configuration Conditions

Spring Boot provides several condition annotations so auto-configuration only creates beans when the environment satisfies specific requirements.

| Annotation | Condition | Example usage |
|---|---|---|
| `@ConditionalOnMissingBean` | No bean of the specified type/name exists yet | Create a replaceable default implementation |
| `@ConditionalOnBean` | The specified bean already exists | Create an adapter only when `CatalogRepository` is present |
| `@ConditionalOnClass` | The class is present on the classpath | Enable the Kubernetes adapter when the SDK is on the classpath |
| `@ConditionalOnProperty` | A property matches the condition | Enable a provider adapter based on `broker.provider.type` |
| `@ConditionalOnResource` | The specified resource exists | Load extra configuration when a schema file is present |
| `@ConditionalOnWebApplication` | The application is a matching web application | Configure endpoints only in a web context |

### 9.1. Example: Selecting a Provider Adapter by Property

A broker may support both a Kubernetes provider and a dedicated database provider. You should not create both implementations and leave Spring to pick unpredictably. Use a property condition so only the configured adapter is created:

```java
@Configuration(proxyBeanMethods = false)
public class ProviderAdapterConfiguration {

    @Bean
    @ConditionalOnProperty(
            prefix = "broker.provider",
            name = "type",
            havingValue = "kubernetes")
    ProviderResourceClient kubernetesProvider(KubernetesClient client) {
        return new KubernetesProviderResourceClient(client);
    }

    @Bean
    @ConditionalOnProperty(
            prefix = "broker.provider",
            name = "type",
            havingValue = "postgres")
    ProviderResourceClient postgresProvider(DataSource dataSource) {
        return new PostgresProviderResourceClient(dataSource);
    }
}
```

`KubernetesClient`, `DataSource`, and the adapters are application-provided dependencies. Corresponding configuration:

```yaml
broker:
  provider:
    type: kubernetes
```

If the property does not match any condition, no provider bean is created. When a service strictly requires `ProviderResourceClient`, the application should fail fast with a clear error instead of silently falling back to an incorrect provider.

### 9.2. Combining Multiple Conditions

A custom auto-configuration can combine classpath, property, and missing-bean conditions:

```java
@AutoConfiguration
@ConditionalOnClass(KubernetesClient.class)
@ConditionalOnProperty(
        prefix = "broker.provider",
        name = "type",
        havingValue = "kubernetes")
public class KubernetesBrokerAutoConfiguration {

    @Bean
    @ConditionalOnMissingBean(ProviderResourceClient.class)
    ProviderResourceClient kubernetesProvider(KubernetesClient client) {
        return new KubernetesProviderResourceClient(client);
    }
}
```

This example applies when packaging auto-configuration as a starter. If the application declares configuration classes itself, it does not necessarily need `@AutoConfiguration`; `@Configuration` with appropriate conditions can be used instead.

When publishing a custom starter, register the auto-configuration class in:

```text
META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports
```

Each line contains the fully qualified name of an auto-configuration class. Do not place auto-configuration classes in packages picked up by component scanning like regular application configuration; Spring Boot loads them via the auto-configuration imports mechanism.

## 10. Customizing the API Version and Base Path

Some settings can be changed via properties without replacing beans:

```yaml
spring:
  cloud:
    openservicebroker:
      base-path: /broker
      api-version: 2.17
```

`base-path` changes the prefix of OSB endpoints, for example `/broker/v2/catalog`. `api-version` configures the OSB version that the broker requires the platform to send in `X-Broker-API-Version`.

If the application provides a `BrokerApiVersion` bean, that bean takes precedence over the `api-version` property:

```java
@Configuration(proxyBeanMethods = false)
public class BrokerApiVersionConfiguration {

    @Bean
    BrokerApiVersion brokerApiVersion() {
        return new BrokerApiVersion("2.17");
    }
}
```

By default, API version checking allows any version. When a specific version is configured, the framework returns `412 Precondition Failed` if the platform header does not match. A dedicated property is available if you need to disable checking; only change it when you thoroughly understand platform compatibility.

## 11. Security Is Not Enabled Automatically Just by Using the Starter

Spring Cloud Open Service Broker provides API controllers and protocol handling, but it does not automatically configure authentication/authorization for the endpoints. The application must integrate Spring Security or an equivalent protection mechanism for `/v2/**`.

If the application declares its own `SecurityFilterChain`, this is an application configuration bean and must be designed for the web stack in use. Use servlet security with Spring MVC; use reactive security with WebFlux. Do not copy a servlet `SecurityFilterChain` into a WebFlux application.

In addition to platform authentication, ensure broker endpoints are not accidentally exposed publicly through a reverse proxy, API gateway, or ingress. Dashboard endpoints and internal management APIs also need separate rules; do not open up the entire application just to permit `/v2/**`.

## 12. Testing Auto-configuration Results

When replacing default beans, verify that the application context contains the right beans and that controllers still function properly. Do not merely verify that a configuration class was scanned.

### 12.1. Testing Bean Back-Off with `ApplicationContextRunner`

`ApplicationContextRunner` lets you build a minimal context and test auto-configuration conditions without starting a full web server.

Conceptual example:

```java
class BrokerAutoConfigurationTests {

    private final ApplicationContextRunner contextRunner =
            new ApplicationContextRunner()
                    .withConfiguration(AutoConfigurations.of(
                            ServiceBrokerAutoConfiguration.class));

    @Test
    void customCatalogServiceMakesDefaultBackOff() {
        contextRunner
                .withBean(Catalog.class, this::sampleCatalog)
                .withBean(CatalogService.class, CustomCatalogService::new)
                .run(context -> {
                    assertThat(context).hasSingleBean(CatalogService.class);
                    assertThat(context.getBean(CatalogService.class))
                            .isInstanceOf(CustomCatalogService.class);
                });
    }
}
```

This is a test skeleton; `sampleCatalog()` and the `CustomCatalogService` constructor must be implemented in the test. Depending on your dependency version, minimal extra configuration may be needed to satisfy the auto-configuration's dependencies.

### 12.2. Recommended Test Matrix

| Case | Expected outcome |
|---|---|
| `Catalog` present, no `CatalogService` | Framework creates `BeanCatalogService` |
| `Catalog` and custom `CatalogService` present | Only the custom service is used |
| Neither `Catalog` nor `CatalogService` present | Catalog endpoint lacks a valid implementation; context/endpoint reports a configuration error |
| No `ServiceInstanceBindingService` | Framework creates `NonBindableServiceInstanceBindingService` |
| Custom `ServiceInstanceBindingService` present | Default non-bindable bean backs off |
| No `ServiceInstanceService` | Broker fails to start due to missing required bean |
| Flow bean present | Flow is added to the corresponding registry |
| Custom registry bean present | Default auto-configured registry backs off; custom registry must include all required flows |
| Only WebFlux starter present | WebFlux controller auto-configuration is activated |
| Only MVC starter present | MVC controller auto-configuration is activated |
| Both `BrokerApiVersion` bean and property present | Bean takes precedence |

Beyond context tests, include integration tests calling `/v2/catalog`, provision, binding, and last operation to confirm controllers inject the intended service implementations.

## 13. Common Configuration Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Assuming the starter pulls in a web stack automatically | Endpoint auto-configuration is not activated | Add `spring-boot-starter-web` or `spring-boot-starter-webflux` |
| Creating a `Catalog` bean while expecting a dynamic catalog | Framework uses `BeanCatalogService` from the static catalog | Provide a `CatalogService` if dynamic sources must be queried |
| Implementing a custom service against the wrong interface | Auto-configuration still creates the default bean or context lacks the bean | Check the exact return type and interface |
| Using `@Primary` to replace a default bean | The default bean may still be created; can cause two candidates | Register a bean with the right type so `@ConditionalOnMissingBean` backs off |
| Setting `bindable=true` without implementing a binding service | Bind requests are not handled properly | Provide `ServiceInstanceBindingService` |
| Assuming `ServiceInstanceService` has a default bean | Application fails at startup | Register the application's implementation |
| Declaring a new registry just to add one flow | Loses the default registry and other auto-configured flows | Use a flow bean or inject the existing registry |
| Including two web stacks unintentionally | Can produce hard-to-control controller/filter configurations | Pick the appropriate web stack and verify conditions |
| Assuming the starter enables security automatically | Broker endpoints may not be protected as intended | Configure Spring Security separately for MVC/WebFlux |
| Custom catalog ignores ETag/caching | Platform must download the full catalog repeatedly | Handle `If-None-Match`, ETag, and cache policy |

### 13.1. Why Not Override by Bean Name?

Spring Boot discourages bean definition overriding by name by default. Auto-configuration extensibility is based on type conditions, not on declaring a bean with the same name as a library bean. Therefore, creating a custom bean implementing the target interface is a clearer and more reliable replacement approach.

`@Primary` only tells Spring which candidate to choose when multiple beans of the same type exist at an injection point. It is not a mechanism to prevent auto-configuration from creating a default bean. To make the framework back off, you must satisfy its condition, typically by supplying a bean of the right type before auto-configuration runs.

## 14. Process for Selecting an Extension Point

When broker behavior needs to be changed, select in the following order:

1. If you only need to change configuration values such as base path or API version, prefer properties.
2. If you need a static catalog, provide a `Catalog` bean or externalized catalog properties.
3. If you need a dynamic catalog or custom ETags, provide `CatalogService`.
4. If the service supports binding, provide `ServiceInstanceBindingService`.
5. Always provide `ServiceInstanceService` for instance lifecycle operations.
6. If you only need auditing, metrics, or pre/post-operation hooks, add event flow beans or use the existing registry.
7. Only create a custom registry or custom auto-configuration when you truly need to change how the framework registers extension points.
8. Test conditions and the application context to confirm default beans backed off in the right places.

```mermaid
flowchart TD
    NEED[Want to customize the broker]
    PROP{Only change properties?}
    CFG[Set application.yml / properties]
    CATALOG{Static or dynamic catalog?}
    CBEAN[Provide Catalog bean]
    CSVC[Provide CatalogService]
    BIND{Any bindable plans?}
    BSVC[Provide ServiceInstanceBindingService]
    INST[Provide ServiceInstanceService]
    FLOW{Only need operation hooks?}
    FLOWBEAN[Add event flow bean / use existing registry]
    AUTO[Write custom auto-configuration when needed]
    TEST[Verify context and endpoints]

    NEED --> PROP
    PROP -->|Yes| CFG --> TEST
    PROP -->|No| CATALOG
    CATALOG -->|Static| CBEAN --> BIND
    CATALOG -->|Dynamic| CSVC --> BIND
    BIND -->|Yes| BSVC --> INST
    BIND -->|No| INST
    INST --> FLOW
    FLOW -->|Yes| FLOWBEAN --> TEST
    FLOW -->|No / deeper extension needed| AUTO --> TEST
```

## 15. Pre-Deployment Checklist

- [ ] The application has exactly one suitable web stack to activate broker endpoint auto-configuration.
- [ ] It is clear that the default `CatalogService` is only created when `Catalog` exists and no custom service is present.
- [ ] A custom `CatalogService` is used if the catalog must be loaded dynamically or needs custom ETags.
- [ ] `ServiceInstanceService` and its required operations are provided.
- [ ] If there are bindable plans, a custom `ServiceInstanceBindingService` is provided.
- [ ] `NonBindableServiceInstanceBindingService` is relied upon only when the catalog does not support binding.
- [ ] Event flows are added via flow beans or an existing registry when only hooks are needed.
- [ ] If a custom registry is declared, all required flows have been recreated and verified.
- [ ] Appropriate condition annotations and return types are used for custom auto-configurations.
- [ ] `@Primary` or duplicate bean names are not relied upon to override auto-configuration.
- [ ] Bean back-off is tested using `ApplicationContextRunner` or context tests.
- [ ] `/v2/**` endpoints and web-stack security configurations are tested.

## 16. References

- [Spring Cloud Open Service Broker 4.4.1 — Configuring the Service Broker](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/#configuring-the-service-broker)
- [Spring Cloud Open Service Broker 4.4.1 — ServiceBrokerAutoConfiguration API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/autoconfigure/web/ServiceBrokerAutoConfiguration.html)
- [Spring Cloud Open Service Broker 4.4.1 — Event Flow Configuration](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/#example-event-flow-configuration)
- [Spring Boot — Creating Your Own Auto-configuration](https://docs.spring.io/spring-boot/reference/features/developing-auto-configuration.html)
- [Spring Boot — Condition Annotations](https://docs.spring.io/spring-boot/reference/features/developing-auto-configuration.html#features.developing-auto-configuration.condition-annotations)

The default beans and API examples in this article are based on Spring Cloud Open Service Broker 4.4.1. Condition annotations and auto-configuration registration are based on Spring Boot; when upgrading Spring Boot or Spring Cloud Open Service Broker, cross-check the corresponding dependency versions and API docs.
