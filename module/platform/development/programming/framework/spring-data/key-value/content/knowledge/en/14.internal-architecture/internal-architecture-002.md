# Role of KeyValueRepositoryFactoryBean and KeyValueRepositoryFactory

In the **SPRING_DATA_KEY_VALUE** module, a repository is the interface that services use to store, find, and delete entities by keyspace and ID. When an application enables Spring Data Map repositories, Spring does not generate a separate implementation per interface through manual code generation. The repository infrastructure uses `KeyValueRepositoryFactoryBean` to integrate with the Spring bean lifecycle, and then uses `KeyValueRepositoryFactory` to create the runtime repository.

The two classes have similar names but perform two different jobs. `KeyValueRepositoryFactoryBean` is the bridge between the Spring IoC container and the repository creation mechanism. `KeyValueRepositoryFactory` is the specialized factory for Spring Data KeyValue, responsible for creating the repository object based on entity metadata, `KeyValueOperations`, and the corresponding query components.

## 1. Overall Architectural Picture

The repository creation flow can be visualized as follows:

```mermaid
flowchart TD
    A[EnableMapRepositories] --> B[Repository configuration / package scan]
    B --> C[KeyValueRepositoryFactoryBean]
    C --> D[KeyValueRepositoryFactory]
    D --> E[Repository proxy]
    E --> F[SimpleKeyValueRepository: CRUD base]
    E --> G[Query execution]
    F --> H[KeyValueOperations]
    G --> H
    H --> I[KeyValueTemplate]
    I --> J[KeyValueAdapter]
    J --> K[Map or other backend]
```

These steps illustrate the role of each layer:

- `@EnableMapRepositories` enables discovering repository interfaces in the declared packages.
- `KeyValueRepositoryFactoryBean` registers and manages repository creation as a Spring bean.
- `KeyValueRepositoryFactory` creates the repository proxy and wires CRUD/query behaviors.
- `SimpleKeyValueRepository` provides the base implementation for KeyValue operations.
- `KeyValueOperations` is the data store operations API; `KeyValueTemplate` is the implementation typically configured with an adapter.
- `KeyValueAdapter` performs operations on the backend, such as an in-memory Map.

Implementation names and wiring details may vary between Spring Data versions. When deep customization is needed, verify the API of the exact version used by the project.

## 2. What Is KeyValueRepositoryFactoryBean?

`KeyValueRepositoryFactoryBean` belongs to the repository infrastructure of Spring Data KeyValue. It is a Spring `FactoryBean` for KeyValue repositories, and also participates in Spring Data Commons' common `RepositoryFactoryBeanSupport` mechanism.

A `FactoryBean` is a special bean in Spring: the container manages the factory bean, while the object that the application injects under the regular bean name is the product created by the factory. In this case, the product is the repository proxy for an interface such as `CustomerRepository`.

The factory bean has key responsibilities:

1. Receives the repository interface to create, for example `CustomerRepository`.
2. Receives the KeyValue store access configuration, usually through `KeyValueOperations` configured from a template.
3. Participates in the Spring Data repository initialization lifecycle via `RepositoryFactoryBeanSupport`.
4. Creates `KeyValueRepositoryFactory` to perform the concrete repository creation.
5. Exposes the created repository to the Spring container for injection into services or other beans.

The factory bean is not where a service calls `save` or `findById` directly. The service uses the repository interface; the factory bean operates during application initialization.

## 3. What Is KeyValueRepositoryFactory?

`KeyValueRepositoryFactory` is the specialized factory for KeyValue repositories and is built on Spring Data Commons' `RepositoryFactorySupport` mechanism. It knows how to create a repository implementation suited to the key-value model.

The factory needs `KeyValueOperations` so that the created repository can interact with the data store. From these operations, the factory can use the mapping context to obtain entity metadata, determine identifier information, and create the appropriate repository implementation.

The factory's core responsibilities include:

- Determining the base implementation for the KeyValue repository, typically `SimpleKeyValueRepository`.
- Creating entity/ID information from mapping metadata so CRUD operations know the domain type and identifier.
- Combining the base implementation with extension components from the Spring Data repository infrastructure.
- Providing the mechanism for handling query methods according to the query strategy supported by the KeyValue module.
- Creating the final proxy that implements the repository interface declared by the application.

The factory does not store data into a Map itself. It creates the repository and connects it to `KeyValueOperations`; actual storage is handled by the template and adapter.

## 4. Distinguishing the Two Classes

| Aspect | `KeyValueRepositoryFactoryBean` | `KeyValueRepositoryFactory` |
|---|---|---|
| Role | Integrates with the Spring container | Creates the runtime repository |
| Base class | `RepositoryFactoryBeanSupport` mechanism | `RepositoryFactorySupport` mechanism |
| Key inputs | Repository interface and KeyValue operations/configuration | `KeyValueOperations` and repository metadata |
| When active | During bean registration/initialization | When the factory bean requests repository creation |
| Output | Exposes the repository as a Spring bean | Repository proxy built from base implementation and query support |
| Called directly by business callers? | No | No |

A concise way to remember: **The FactoryBean helps Spring manage the repository product; the Factory builds that repository product itself.**

## 5. The Repository Interface Declared by the Application

Example entity and repository:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String status;

    protected Customer() {
    }

    public Customer(String id, String name, String status) {
        this.id = id;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Iterable<Customer> findByStatus(String status);
}
```

`CustomerRepository` is only an interface. The application does not write a `CustomerRepositoryImpl` class just to implement standard CRUD operations. When the repository is properly registered, Spring Data creates a proxy to fulfill this interface.

The first generic parameter specifies the `Customer` entity; the second specifies the `String` ID type. The entity's `@Id` field must match the declared ID type. `@KeySpace` indicates the logical namespace the entity uses.

## 6. How Does Repository Scanning Trigger the Factory Bean?

With the Map adapter, configuration typically uses `@EnableMapRepositories`:

```java
@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.customer.repository",
    keyValueTemplateRef = "keyValueTemplate"
)
public class CustomerRepositoryConfiguration {
}
```

The template can be configured with a Map adapter:

```java
@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

When repository configuration is processed, the Spring Data Map registrar/extension scans the specified packages and detects valid repository interfaces. The infrastructure registers a bean definition based on the appropriate repository factory bean, binding the repository interface to the referenced template. When Spring instantiates the bean, the factory bean creates `KeyValueRepositoryFactory` and obtains the repository proxy.

Bean definition registration details live inside the Spring Data infrastructure. Normally, the application only needs to enable repository scanning, provide a properly named template, and place interfaces in the scanned packages; there is no need to invoke the factory constructor manually.

## 7. What Parts Make Up the Repository Proxy?

The repository received by a service is usually a proxy generated by Spring Data. The proxy combines multiple behaviors:

1. **Repository interface:** the contract declared by the application, such as `CustomerRepository`.
2. **Base repository implementation:** provides basic operations, typically `SimpleKeyValueRepository` in the KeyValue infrastructure.
3. **Query methods:** derived methods such as `findByStatus`, parsed and executed via the query infrastructure.
4. **Repository fragments/custom implementation:** extensions provided by the application or framework if configured.
5. **Spring proxy infrastructure:** supports mechanisms such as transaction interception, exception translation, or other advisors when configured and supported.

Therefore, when calling:

```java
customerRepository.save(customer);
customerRepository.findById("cus-1001");
customerRepository.findByStatus("ACTIVE");
```

the proxy routes each call to the appropriate behavior. CRUD is handled by the base implementation; query methods are handled by the query mechanism. Both go through operations to access the backend.

## 8. Role of SimpleKeyValueRepository and KeyValueOperations

`SimpleKeyValueRepository` is the base implementation of a KeyValue repository. It implements CRUD operations using `KeyValueOperations` along with entity/ID metadata.

`KeyValueOperations` is the abstraction for operations on a key-value store. In common setups, `KeyValueTemplate` implements this abstraction and uses a `KeyValueAdapter` underneath.

```mermaid
flowchart TD
    A[CustomerRepository proxy] --> B[SimpleKeyValueRepository]
    B --> C[KeyValueOperations]
    C --> D[KeyValueTemplate]
    D --> E[MapKeyValueAdapter]
    E --> F[Concurrent Map in process]
```

The repository layer does not need to know whether the adapter uses a Map or another backend. It calls operations; the template coordinates mapping and queries; the adapter executes operations according to backend capabilities.

This layering makes it possible to swap adapters without necessarily changing services or repository interfaces. However, query capabilities, concurrency, durability, and performance still depend on the new backend.

## 9. How Does the Factory Obtain Entity and ID Metadata?

To create a properly typed repository, Spring Data needs to know:

- Domain type: for example `Customer`.
- ID type: for example `String`.
- The property annotated with `@Id`.
- The entity's keyspace, declared via `@KeySpace` or resolved by mapping convention.
- Mapping metadata needed to read/write the entity.

The mapping context supplies metadata to the factory and repository implementation. As a result, the repository does not need to receive the ID field name or keyspace on each CRUD call.

Example:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

With this declaration, the repository has domain type `Customer`, ID type `String`, and identifier metadata derived from `@Id`. If the generic ID type does not match the ID property type, errors may appear at compile time or during mapping/lookup depending on usage.

## 10. Query Methods Go Through the Factory and Query Infrastructure

The factory does not only create the base CRUD repository. The Spring Data repository infrastructure also prepares the query method resolution mechanism. With a method such as:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Iterable<Customer> findByStatus(String status);
}
```

Spring Data parses the method name, identifies the `status` property, and matches the corresponding parameter. The query is passed through the KeyValue module's query infrastructure to execute on operations/adapter.

This is why property names in the method must match the entity metadata. The factory and query infrastructure need metadata to build the appropriate criteria; the adapter executes the query according to its supported capabilities. Do not assume all query keywords or performance characteristics are identical across adapters.

## 11. Repository Creation Lifecycle in an Application

The lifecycle can be summarized in sequence:

1. The application starts up and reads the `@EnableMapRepositories` configuration.
2. The repository registrar scans packages and identifies repository interfaces.
3. Spring registers a bean definition for each repository's factory bean.
4. Spring instantiates `KeyValueRepositoryFactoryBean` and supplies the repository interface and required operations.
5. The factory bean creates `KeyValueRepositoryFactory`.
6. The factory reads entity metadata, selects the base implementation, and configures query support.
7. The factory builds the repository proxy.
8. Spring registers the proxy in the container; services can inject and use it.
9. When a service calls the repository, the proxy dispatches to the base implementation or query method, and then executes through `KeyValueOperations` and the adapter.

```mermaid
sequenceDiagram
    participant App as ApplicationContext
    participant Scan as Repository Registrar
    participant FB as KeyValueRepositoryFactoryBean
    participant F as KeyValueRepositoryFactory
    participant P as Repository Proxy
    participant Ops as KeyValueOperations
    participant A as KeyValueAdapter
    App->>Scan: Process @EnableMapRepositories
    Scan->>App: Register repository FactoryBean definition
    App->>FB: Instantiate and configure
    FB->>F: Create repository factory
    F->>F: Resolve entity metadata and query support
    F->>P: Build repository proxy
    P-->>App: Expose repository bean
    App->>P: Inject into service
    P->>Ops: Execute CRUD/query operation
    Ops->>A: Access key-value store
```

The factory only needs to create the repository once during bean initialization. Subsequent business requests use the Spring-managed proxy; no new factory is created for each `save` or `findById` call.

## 12. Why Should You Not Instantiate FactoryBean or Factory Manually?

In a normal application, you should not manually write:

```java
// Not the standard way to configure a repository
KeyValueRepositoryFactory factory =
        new KeyValueRepositoryFactory(keyValueOperations);
```

Creating the factory manually bypasses the integration provided by the Spring Data repository infrastructure, such as repository scanning, bean configuration, lifecycle management, query lookup strategy, and proxy components. The factory also needs metadata and configuration consistent with the running context.

Let `@EnableMapRepositories` or the appropriate auto-configuration mechanism manage repository registration. Only customize the factory bean/factory when there is a specific infrastructure requirement and you have checked the extension points of the Spring Data version in use.

## 13. When Should You Customize the Repository Factory?

Most applications only need to declare repository interfaces and configure a template. Factory customization should only be considered when you need to change how repositories are created, for example:

- Using a custom base repository implementation for a group of repositories.
- Adding shared behavior that repository fragments do not cleanly address.
- Changing how entity information is created or integrating specialized metadata.
- Integrating a custom query execution strategy supported by the framework.

If you only need to add a business operation to one repository, a repository fragment or custom implementation is usually easier to control than replacing the global factory.

When customizing, verify:

1. Whether the factory bean used by the registrar can be replaced through an official extension point.
2. Whether factory constructors and methods have changed across Spring Data versions.
3. Whether the custom base implementation still properly uses `KeyValueOperations` and mapping metadata.
4. Whether query methods, repository fragments, and Spring advisors still work.
5. Whether multi-template setups bind each repository to the right operations.

## 14. Common Errors During Repository Creation

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Repository bean not found | Incorrect package scan or repository scanning not enabled | Check `@EnableMapRepositories` and `basePackages` |
| Factory bean fails to initialize | Template/operations not registered or wrong bean ref | Check `keyValueTemplateRef` and the `KeyValueOperations` bean |
| Repository operates on wrong backend | Multiple templates and repository bound to the wrong one | Check repository configuration and template name |
| Entity metadata error | Missing or invalid `@Id`, invalid entity mapping | Check entity class, ID type, and keyspace |
| Query method not resolved | Invalid property or method signature | Check property names, parameter types, and query support |
| Custom base class has no effect | Factory bean/factory used by registrar is not the intended configuration | Check extension points and actual repository configuration |

When investigating errors, follow the flow from the outside in: repository scanning, factory bean, factory, repository proxy, operations, template, and adapter. This helps determine whether the fault lies in bean registration, proxy creation, mapping, or storage.

## 15. Checklist for Understanding and Configuring Both Factory Classes

| Question | What to Confirm |
|---|---|
| Has the repository interface been scanned? | Correct package and correct enable-repositories annotation |
| Which factory bean is registered? | KeyValue/Map infrastructure uses the appropriate factory bean |
| Which operations does the factory receive? | The repository's intended `KeyValueOperations`/template |
| What is the base implementation? | Repository CRUD uses the appropriate KeyValue implementation |
| Is entity metadata complete? | Valid domain type, ID, keyspace, and mapping |
| How are query methods handled? | Query infrastructure resolves the right properties and parameters |
| Has the proxy been injected? | Service receives the Spring-managed repository bean |
| Where does the adapter point? | The configured Map or backend |

`KeyValueRepositoryFactoryBean` and `KeyValueRepositoryFactory` are two links in Spring Data's repository creation process. The factory bean integrates the repository with the Spring container; the specialized factory builds the proxy from entity metadata and `KeyValueOperations`. Understanding this boundary makes it easier to trace flows from the repository interface to the CRUD/query implementation and adapter, as well as knowing whether to configure repository scanning, the template, or an extension point when behavior needs to change.
