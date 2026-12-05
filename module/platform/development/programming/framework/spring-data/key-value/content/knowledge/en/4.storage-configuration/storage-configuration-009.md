# Lifecycle of ApplicationContext, Template, and Adapter

In Spring Data KeyValue, `ApplicationContext`, `KeyValueTemplate`, and `KeyValueAdapter` have closely coupled lifecycles. `ApplicationContext` creates and manages beans; the template provides the data operations API for the application; the adapter executes those operations on a concrete storage mechanism. Understanding this relationship helps you properly configure a shared adapter, avoid accidentally creating multiple Map stores, and release backend resources when the application stops.

In the **SPRING_DATA_KEY_VALUE** module, this section focuses on the lifecycle from when Spring starts, creates the KeyValue components, and handles storage requests through to closing the context. The examples use `MapKeyValueAdapter` for illustration; the same bean management principles apply when integrating other adapters, though resource initialization and release depend on the backend.

## 1. Role of Each Component

### 1.1. ApplicationContext

`ApplicationContext` is Spring's IoC container. It reads configuration, registers bean definitions, instantiates objects, wires dependencies, applies post-processing mechanisms, and manages the lifecycle of the beans it owns.

In a Spring Boot application, the framework initializes the context at startup and closes it during an orderly shutdown. In standalone Spring applications or tests, you can create and close the context directly. KeyValue components registered in the context are managed according to that lifecycle.

### 1.2. KeyValueAdapter

`KeyValueAdapter` is the boundary between the KeyValue API and the actual store. It performs foundational operations such as writing, reading, deleting, and searching data according to the backend's capabilities. In the Map example, `MapKeyValueAdapter` holds entries in a data structure inside process memory.

An adapter may manage only an in-memory data structure, or it may hold references to external resources such as a client, connection factory, or pool. The lifecycle that needs to be managed therefore differs:

- A simple Map adapter does not need to close a server connection.
- An adapter backed by a remote store must reuse an appropriate client/connection factory and release resources if the adapter owns them.
- If the client is managed by another bean, the adapter should not unilaterally close that shared client.

### 1.3. KeyValueTemplate

`KeyValueTemplate` implements the `KeyValueOperations` API so the application can operate on data through the adapter. The template takes the adapter and necessary mapping metadata, then coordinates operations at the domain object level.

The template is a data access layer, not an independent data store and not a server. If a template is created with Map adapter A, operations through that template go to Map A. Another template created with Map adapter B can see a different dataset even if both use the same entity type and the same API.

### 1.4. Repository

Repositories provide an API close to the business domain, such as `save`, `findById`, and `deleteById`. Spring Data creates the repository implementation/proxy based on the KeyValue configuration and the referenced template. Repositories and the template must use the same storage infrastructure if you expect data written via one API to be readable via the other.

## 2. Dependency Relationships Between Beans

A typical application structure can be visualized as follows:

```mermaid
flowchart TD
    A[ApplicationContext] --> B[Mapping metadata]
    A --> C[KeyValueAdapter]
    A --> D[KeyValueTemplate]
    C --> D
    B --> D
    D --> E[Repository proxy]
    E --> F[Service]
    F --> G[Controller or application code]
```

The diagram shows the conceptual relationships: the context manages the beans; the template needs the adapter and mapping metadata; repositories use the template; services call repositories or the template. Which beans are auto-created and which are declared by the application depend on your configuration, Spring Data modules, and library version.

The important rule is to express dependencies via constructor parameters or `@Bean` method parameters. When Spring sees that a bean needs an adapter, it creates and injects the matching adapter before completing the dependent bean. As a result, initialization order follows the dependency graph rather than line order in configuration files.

Do not instantiate adapters or templates with `new` scattered across services or controllers. Such objects live outside Spring's management, easily produce multiple instances, do not share the same store, and do not automatically receive container initialization or destruction callbacks.

## 3. Bean Lifecycle in ApplicationContext

For standard singleton beans, the process proceeds through the following main stages:

1. **Configuration loading:** Spring reads Java configurations, component scans, and bean declarations; Spring Data registrars may register repository infrastructure.
2. **Bean instantiation:** the container creates singletons and resolves dependencies. The adapter is created before the template if the template depends on that adapter.
3. **Dependency injection and post-processing:** Spring injects dependencies, invokes container-aware callbacks, and lets `BeanPostProcessor` instances process beans. Repository infrastructure may create proxies at this stage.
4. **Initialization:** callbacks such as `@PostConstruct`, `InitializingBean.afterPropertiesSet()`, or `initMethod` execute according to Spring's initialization workflow.
5. **Usage:** once context refresh finishes, the application obtains repositories or templates from the context to execute data operations.
6. **Context shutdown:** Spring stops lifecycle-aware beans and invokes destruction callbacks for singletons managed by the context. Resources owned by beans should be released here.

Callbacks have a specific order within Spring's lifecycle; do not rely on an assumed ordering across different callback mechanisms. If a component requires an adapter or client to be ready, declare a direct dependency so the container guarantees the dependent bean initializes after its dependency.

### 3.1. Singleton Is the Default Scope

Beans declared with `@Bean` have singleton scope by default. Singleton here means one instance per bean definition within a single container—not one instance across the entire JVM or one instance shared across all `ApplicationContext` instances.

Therefore:

- A singleton template injected into multiple services shares the same template instance.
- If a template and repositories reference the same adapter bean, they can operate on the same store.
- Two independent contexts have two separate Map adapters if each context creates its own adapter.
- If a Map object or external client is intentionally shared across contexts, the data scope depends on that shared object, not on singleton scope extending on its own.

Singleton scope also does not automatically guarantee thread safety. When multiple concurrent requests use the same adapter, verify the concurrency guarantees of the adapter and backend themselves. Do not infer that a Map, custom adapter, or read-modify-write sequences are safe merely because the bean is a singleton.

## 4. Configuring a Shared Adapter and Template

The example below configures a Map adapter as a bean, creates a template from that adapter, and instructs repositories to use the exact template named `keyValueTemplate`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.catalog",
        keyValueTemplateRef = "keyValueTemplate"
)
class KeyValueConfiguration {

    @Bean
    MapKeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

Replace the repository package according to your application. The example illustrates explicitly registering an adapter and template; check annotation names, constructors, and repository configuration options against the Spring Data version in use.

Notice that the `keyValueTemplate` method receives the adapter as a parameter. Spring injects the registered `keyValueAdapter` bean, so the template and the repositories configured to reference it share the same Map infrastructure. If you create another `new MapKeyValueAdapter()` inside each template, each adapter can hold its own store and data written through one will not appear in the other.

In setups using auto-configuration or another repository registrar, verify which template bean repositories actually reference. Do not simply see a `KeyValueTemplate` bean in the context and assume all repositories use it.

## 5. Injecting and Using the Template in a Service

Once the template is registered, a service can receive the dependency through its constructor:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
class ProductService {

    private final KeyValueOperations keyValueOperations;

    ProductService(KeyValueOperations keyValueOperations) {
        this.keyValueOperations = keyValueOperations;
    }

    Product find(String id) {
        return keyValueOperations.findById(id, Product.class);
    }
}
```

In applications with multiple templates or multiple backends, use a qualifier or bean name to clearly specify which template to inject. If only one matching bean exists, Spring can resolve it by type; when multiple beans share the same type, injection is ambiguous without further qualification.

Constructor injection makes dependencies explicit as soon as the service is created. It also simplifies testing because an appropriate implementation or template can be supplied in tests without changing business logic.

## 6. Initializing and Releasing Adapter Resources

The Map adapter typically does not hold sockets or connection pools that need closing. With custom adapters or adapters connecting to remote backends, clearly identify which bean owns the client and which beans merely use that client.

If an adapter creates and owns a client that exposes a `close()` method, you can declare a destroy callback on the bean:

```java
@Bean(destroyMethod = "close")
CustomKeyValueAdapter keyValueAdapter() {
    return new CustomKeyValueAdapter(/* backend configuration */);
}
```

`CustomKeyValueAdapter` here is an illustrative name for an application adapter; the actual class must provide a `close()` method and be implemented according to the backend contract. When the context closes, Spring invokes the bean's destroy method. Spring also supports lifecycle mechanisms such as `@PreDestroy` and `DisposableBean`; pick one appropriate mechanism and avoid closing the same resource multiple times.

If the client is managed by a connection factory bean or an external library, inject that client into the adapter and let the owning bean handle closing it. Closing a shared client from inside an adapter can break other components still using it.

For resources that require starting and stopping with the lifecycle, consider `SmartLifecycle` or an appropriate Spring lifecycle mechanism. Use it only when the component genuinely has start/stop phases; a simple Map adapter does not need extra lifecycle complexity.

## 7. What Happens When ApplicationContext Closes?

During a normal context shutdown, Spring invokes destruction callbacks on singleton beans and releases resources they own. For the template and Map adapter, references held by the context are released when the beans are no longer in use; memory is reclaimed by JVM garbage collection.

This **does not mean Map data is written to disk**. Closing `ApplicationContext` does not create persistence, does not export data to files, and does not guarantee data recovery after the process restarts. If an adapter holds a reference to a Map owned by another component, that Map object may remain alive, yet the data still exists only in memory and has no durability guarantee when the JVM terminates.

With external backends, closing the context typically releases clients or connection pools according to resource ownership configuration. Data may remain in the backend after the application stops, but that is a property of the backend and its storage policy—not the result of `KeyValueTemplate` automatically flushing data on shutdown.

Do not rely on `ContextClosedEvent` as the sole mechanism to protect critical data. If you need backups, flushing, snapshots, or durable writes, use mechanisms supported by the backend and design dedicated operational procedures. Shutdown hooks only run when the process has a chance to terminate cleanly; machine failures, forced kills, or power loss can bypass those callbacks.

## 8. Managing Multiple ApplicationContexts and Multiple Adapters

Some applications create separate contexts per area or per test. Each context can contain its own template and adapter. This is helpful for isolating configuration, but can also produce unexpected differences in visible data.

For example, if two contexts both declare:

```java
@Bean
MapKeyValueAdapter keyValueAdapter() {
    return new MapKeyValueAdapter();
}
```

each context creation instantiates a new Map adapter. A repository in context A saving `product-1` does not mean a repository in context B can read that entry. If the goal is sharing data, connect both contexts to the same appropriate backend or share a store object in an intentional, controlled way.

In tests, prefer isolated contexts so results do not depend on state from other tests. Close contexts after completion to release resources. If using a test framework's context cache, understand when contexts are reused or evicted to avoid confusion about data lifecycle in the Map.

## 9. Verifying Lifecycle with a Hands-On Exercise

Create a small application with `Product`, a Map adapter, a `KeyValueTemplate`, and a repository. Perform these steps:

1. Start the application and confirm the adapter, template, and repository beans are created successfully.
2. Save a product through the repository.
3. Read that product through the template using the same adapter and compare the result.
4. Update the product via one API and read it back via the other to verify both components share the store.
5. Close the context cleanly.
6. Create a new context with the same Map configuration and try reading the product again.
7. Observe that the new Map adapter does not automatically restore entries from the previous context.

You can also write a test verifying resource cleanup on a mock adapter:

```java
class TrackingAdapter implements AutoCloseable {

    private boolean closed;

    @Override
    public void close() {
        closed = true;
    }

    boolean isClosed() {
        return closed;
    }
}
```

Register `TrackingAdapter` as a bean with an appropriate destroy method, close the context, and assert `isClosed()`. This test confirms the destruction callback runs when Spring owns the bean. In real tests, obtain the adapter from the context before closing it and hold the reference to inspect after the context has closed.

## 10. Common Configuration Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Written via template but repository cannot find data | The two components use different adapters or templates | Check bean names, qualifiers, and `keyValueTemplateRef`. |
| Data lost after creating a new context | The new context created a new Map adapter | Check store ownership scope and determine whether a durable backend is needed. |
| Multiple `KeyValueOperations` beans cause injection error | Multiple templates of the same type without specifying which bean | Use `@Qualifier` or explicit bean names. |
| Backend client is not closed | The client-owning bean lacks an appropriate destroy callback | Check `close()`, `@PreDestroy`, `destroyMethod`, or the lifecycle contract. |
| One service closing the client breaks another service | Adapter closes a shared resource it does not own | Move close responsibility back to the bean owning the client. |
| Concurrency errors under high load | Adapter or backend does not guarantee the access pattern used | Review thread-safety contracts and test concurrency. |
| Expecting Map data to remain after JVM stops | Confusing bean lifecycle with storage durability | Choose a backend with persistence if durable data is required. |

## 11. Self-Assessment Checklist

- [ ] I can explain the roles of `ApplicationContext`, adapter, template, and repository.
- [ ] I understand that Spring resolves dependencies from the bean graph and why constructor injection should be used.
- [ ] I have configured the template to share the exact same adapter as repositories.
- [ ] I understand that singleton means one instance per container and does not imply thread safety.
- [ ] I know how to declare a destroy callback for an adapter that owns closable resources.
- [ ] I distinguish closing a context from durable data persistence.
- [ ] I can explain why two independent contexts can hold two different Map stores.
- [ ] I can verify initialization, usage, and shutdown behavior in a test.

Once you understand this lifecycle, you can trace any data operation from a service through a repository or template down to the adapter and backend, while knowing which component is responsible for initializing, sharing, and releasing resources. This provides a solid foundation for configuring Spring Data KeyValue reliably and accurately assessing the limits of an in-memory Map adapter.
