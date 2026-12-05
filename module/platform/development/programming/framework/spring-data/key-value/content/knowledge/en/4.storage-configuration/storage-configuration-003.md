# Declaring KeyValueAdapter and KeyValueOperations Beans

To use Spring Data KeyValue in a Spring application, you need an adapter that performs storage operations and an object that provides the key–value operations API to the rest of the application. `KeyValueAdapter` handles connecting to the concrete data store; `KeyValueTemplate` implements `KeyValueOperations` and coordinates operations through that adapter.

With an in-memory Map store, you can declare `MapKeyValueAdapter` as the `KeyValueAdapter` bean, then create a `KeyValueTemplate` and expose it as `KeyValueOperations`. This configuration allows services to inject the operations interface, while the repository infrastructure can use the same template to operate on entities.

## Role of Each Bean

| Bean or Abstraction | Role |
|---|---|
| `KeyValueAdapter` | Interfaces with the specific storage mechanism, receiving operations by keyspace and key |
| `MapKeyValueAdapter` | Reference adapter that stores data in process memory |
| `KeyValueOperations` | Interface describing key–value operations available to the application |
| `KeyValueTemplate` | Implements `KeyValueOperations`, connecting operations with the adapter and mapping metadata |
| Repository | Provides an entity/domain-level API, typically using the underlying KeyValue infrastructure |

Two key interfaces to distinguish are `KeyValueAdapter` and `KeyValueOperations`. The adapter is the connection point to the backend; operations is the API used by the application. `KeyValueTemplate` sits between those two parts and implements the operations according to the Spring Data model.

## Configuring MapKeyValueAdapter with Java Configuration

The following example declares the adapter and template separately. Separating the beans lets Spring manage the lifecycle of each component and allows other components to inject the exact abstraction they need.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

The `keyValueAdapter()` method creates the Map adapter. The `keyValueTemplate(...)` method receives the adapter from the Spring container via a `@Bean` method parameter, then creates a template using that adapter. The bean is exposed under the `KeyValueOperations` type, so services can depend on the interface rather than depending directly on the `KeyValueTemplate` implementation class.

The bean name `keyValueTemplate` is also the default name commonly looked up by the Map repository infrastructure. When using Map repositories, keep the bean name aligned with the convention expected by the repository configuration, or configure the corresponding template reference if your infrastructure version provides that attribute.

In Spring, beans have singleton scope by default. Therefore, components in the same application context typically share this adapter and template. That means repositories and services configured with the same template will access the same in-process Map data region.

## Enabling Map Repositories

If the application needs to declare repositories for entities, enable Map repository scanning and restrict the scan package scope:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class MapRepositoryConfiguration {
}
```

Within the scanned package, a repository can extend `KeyValueRepository`:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

The entity needs to provide an identifier property and appropriate keyspace metadata:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    // Constructors, getters, and setters omitted.
}
```

When the repository is initialized, Spring Data uses the entity metadata to determine the entity type, ID, and keyspace. The repository calls into the configured KeyValue infrastructure, and the template then delegates operations to the adapter. Ensure that the repository configuration and template bean reside in the same application context or are wired across contexts properly.

## Injecting KeyValueOperations into a Service

A service should depend on the `KeyValueOperations` interface when it needs direct key–value operations. Constructor injection makes dependencies explicit and facilitates testing:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class KeyValueInspector {

    private final KeyValueOperations operations;

    public KeyValueInspector(KeyValueOperations operations) {
        this.operations = operations;
    }

    // Key-value operations are performed through operations.
}
```

If a service only needs business-level CRUD operations, a repository is usually the better dependency. Use `KeyValueOperations` when you need the direct API or when building a shared component not tied to a specific repository.

Injecting via the interface reduces coupling to the implementation. When switching adapters, the service can remain unchanged if the new backend is configured properly and supports the operation semantics the service relies on. This does not mean all adapters have identical capabilities or identical error behavior.

## Flow at Startup and During Data Writes

When the application context initializes, Spring creates the adapter bean, then creates the template bean with the adapter as a dependency. The enabled repository infrastructure uses the template to create repositories corresponding to entities in the declared packages.

```mermaid
flowchart TD
    A["Spring ApplicationContext"] --> B["KeyValueAdapter bean"]
    B --> C["MapKeyValueAdapter"]
    B --> D["KeyValueTemplate bean"]
    D --> E["KeyValueOperations"]
    E --> F["Service"]
    D --> G["Map repository infrastructure"]
    G --> H["ProductRepository"]
    F --> I["Direct operations"]
    H --> J["Entity-level operations"]
    I --> D
    J --> D
    D --> K["KeyValueAdapter"]
    K --> L["In-memory Map"]
```

For a save through a repository, the general flow is:

1. The service calls a repository method with the entity.
2. The repository uses metadata to determine the entity type, ID, and keyspace.
3. The template coordinates the save operation.
4. The adapter performs the operation against the Map store.

If the service uses `KeyValueOperations` directly, the service calls the operations API instead of calling a repository; the template remains the component coordinating the operation down to the adapter.

## Separating Configuration by Environment

The Map adapter is convenient for examples, testing, or regenerable local data. Because it keeps data in process memory, this configuration does not meet requirements where data must survive application restarts or be automatically shared across multiple instances.

When the application needs another backend, register the adapter corresponding to that backend and create a template using that adapter. Details such as connections, authentication, timeouts, serialization, replication policies, and write acknowledgments belong to the specific adapter/backend. Spring Data KeyValue does not provide a single generic set of configuration properties that replaces every backend's own configuration.

You can use profiles to select bean configurations per environment, but each application context must have a consistent configuration across the adapter, template, and repositories. For example, the local configuration can create a Map adapter; the deployed configuration can create the adapter for the chosen backend. Avoid accidentally loading two `KeyValueOperations` beans of the same type without clearly specifying which component is used by services and repositories.

## Common Configuration Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Repository cannot be created | Repository scanning not enabled or package misconfigured | Check `@EnableMapRepositories` and `basePackages` |
| Template not found | Missing operations bean or bean name does not follow repository infrastructure convention | Check the `keyValueTemplate` bean in the application context |
| Unable to inject `KeyValueOperations` | No matching bean or multiple beans causing ambiguity | Check bean types and count; use explicit configuration |
| Repository writes to a different data region than the service | Repository and service are using different templates/adapters | Check the dependency graph and context configuration |
| Data disappears after restart | Using the in-memory Map adapter | Choose a backend with durable storage if required by the business domain |
| Instances do not see each other's data | Each process has its own map | Use a backend shareable across instances |

When multiple adapters or templates exist, explicitly verify which bean is used by each repository. An application may have multiple key–value stores for different data groups, but repository routing and dependencies must be configured explicitly to avoid reading from or writing to the wrong store.

## Verifying Configuration

After configuring, verify the following in the runtime environment:

1. The application context starts successfully and contains the `KeyValueAdapter` bean.
2. The exact `KeyValueOperations` bean expected by services is present.
3. Repositories are created for the enabled packages and can be injected into services.
4. Save an entity and look it up by ID to confirm that the repository and template access the same store.
5. If using the Map adapter, restart the application to observe that in-memory data is reset; do not use results from a previous run as evidence of durability.

In unit tests, you can inject an appropriate `KeyValueOperations` implementation or create a template with a test adapter. In integration tests, start a real application context to verify bean creation, repository scanning, and wiring between the template and adapter.

Properly declaring these beans equips Spring Data KeyValue with the components needed to perform storage operations. Choosing an adapter must still be based on the data lifecycle, sharing scope, query capabilities, and durability level required by the application.
