# Customizing repositoryBaseClass and repositoryFactoryBeanClass

Spring Data KeyValue creates a repository proxy from the interface declared by the application. The proxy combines the default CRUD implementation, query methods, and repository fragments. When you need to change common behavior across multiple repositories or intervene deeper in the repository creation process, Spring Data lets you customize two configuration points: `repositoryBaseClass` and `repositoryFactoryBeanClass`.

These two attributes live in the repository configuration, such as `@EnableMapRepositories`. They participate in two different stages:

- `repositoryBaseClass` selects the base implementation class that serves as the target for the repository proxy.
- `repositoryFactoryBeanClass` selects the `FactoryBean` responsible for creating the repository factory and repository proxy.

Understanding the difference helps you pick the right extension level. If you only need to add a common method across repositories, a custom base class is usually enough. If you need to change how Spring Data constructs the repository factory, selects query infrastructure, or chooses base classes per repository metadata, then a custom FactoryBean is needed.

## 1. Which Classes Create a Repository?

With Map repositories, configuration typically begins like this:

```java
@Configuration
@EnableMapRepositories(basePackages = "com.example.product.repository")
public class KeyValueConfiguration {
}
```

`@EnableMapRepositories` triggers scanning for repository interfaces in the specified package. Conceptually, repository creation proceeds as follows:

```text
@EnableMapRepositories
        |
        v
MapRepositoriesRegistrar
        |
        v
Repository FactoryBean for each repository interface
        |
        v
KeyValueRepositoryFactory
        |
        +--> select repository base class
        |
        +--> create query lookup strategy
        |
        +--> compose repository fragments
        |
        v
Repository proxy
        |
        v
Service calls repository interface
```

Each key component has a distinct role:

| Component | Responsibility |
|---|---|
| Repository interface | Declares CRUD, query methods, and extension interfaces |
| FactoryBean | Creates the repository factory for a repository interface |
| Repository factory | Creates the target implementation, query methods, and proxy composition |
| Repository base class | Provides the default implementation for repository methods |
| Repository fragments | Adds groups of custom functionality to the proxy |
| Repository proxy | The object injected into services and invoked via the interface |

With Spring Data KeyValue, the default FactoryBean is `KeyValueRepositoryFactoryBean`; the default repository factory is `KeyValueRepositoryFactory`. The factory uses `KeyValueOperations` to build the repository target. KeyValue's base CRUD implementation is `SimpleKeyValueRepository`.

## 2. Distinguishing the Two Configuration Attributes

`repositoryBaseClass` and `repositoryFactoryBeanClass` both accept a class, but they are not interchangeable:

| Attribute | Which class does it select? | When should you customize it? |
|---|---|---|
| `repositoryBaseClass` | Base implementation class of the repository proxy | When adding or changing shared behavior such as `findRequiredById`, normalizing `save`, or adding reusable CRUD rules |
| `repositoryFactoryBeanClass` | FactoryBean that creates the repository factory for each repository interface | When changing factory creation, query infrastructure, repository composition, or selecting base classes by metadata |

In the current Spring Data KeyValue API, `repositoryFactoryBeanClass` defaults to `KeyValueRepositoryFactoryBean`. `repositoryBaseClass` defaults to `DefaultRepositoryBaseClass` as a marker value so the repository factory chooses the store's default base class. For the KeyValue factory, the default base implementation is `SimpleKeyValueRepository`.

You do not need to declare a custom FactoryBean just to add a common CRUD method. Setting a custom base class is sufficient for that case.

## 3. Customizing repositoryBaseClass

Suppose every repository in a module needs a `findRequiredById` method. This method returns the entity if the ID exists and throws a business exception if not found.

First, declare a shared repository interface. `@NoRepositoryBean` tells Spring Data not to create a repository instance directly for this generic interface:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {

    T findRequiredById(ID id);
}
```

Next, create an implementation extending `SimpleKeyValueRepository`:

```java
import java.util.NoSuchElementException;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.repository.support.SimpleKeyValueRepository;
import org.springframework.data.repository.core.EntityInformation;

public class BaseKeyValueRepositoryImpl<T, ID>
        extends SimpleKeyValueRepository<T, ID>
        implements BaseKeyValueRepository<T, ID> {

    public BaseKeyValueRepositoryImpl(
            EntityInformation<T, ID> entityInformation,
            KeyValueOperations operations
    ) {
        super(entityInformation, operations);
    }

    @Override
    public T findRequiredById(ID id) {
        return findById(id).orElseThrow(() ->
                new NoSuchElementException("Entity not found with ID: " + id)
        );
    }
}
```

The constructor must accept the exact components the KeyValue repository factory uses to create a base repository:

- `EntityInformation<T, ID>` provides metadata about the entity and its ID.
- `KeyValueOperations` provides the storage operations used by `SimpleKeyValueRepository`.

Therefore, the custom base class must invoke the superclass constructor with these two arguments. If the constructor is incompatible, the repository factory cannot instantiate the target implementation.

A concrete repository extends the shared interface:

```java
public interface ProductRepository
        extends BaseKeyValueRepository<Product, String> {

    List<Product> findByCategory(String category);
}
```

Finally, configure Map repositories to use the new base class:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.product.repository",
        repositoryBaseClass = BaseKeyValueRepositoryImpl.class
)
public class KeyValueConfiguration {
}
```

All repositories created under this configuration scope will use `BaseKeyValueRepositoryImpl` as their base class. CRUD methods are inherited from `SimpleKeyValueRepository`; `findRequiredById` is added to the shared contract and can be invoked through `ProductRepository`.

## 4. When Should You Use Repository Fragments?

A custom base class affects every repository within the configuration scope. If a feature is only needed for a few repositories, a repository fragment is usually more appropriate.

Example declaring an extension interface:

```java
public interface ProductSearchExtension {

    List<Product> searchByKeyword(String keyword);
}
```

Fragment implementation:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

import org.springframework.data.keyvalue.core.KeyValueOperations;

public class ProductSearchExtensionImpl
        implements ProductSearchExtension {

    private final KeyValueOperations operations;

    public ProductSearchExtensionImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public List<Product> searchByKeyword(String keyword) {
        Objects.requireNonNull(keyword, "keyword must not be null");

        String normalizedKeyword = keyword.toLowerCase(Locale.ROOT);
        List<Product> matches = new ArrayList<>();

        for (Product product : operations.findAllOf(Product.class)) {
            String name = product.getName();
            if (name != null && name.toLowerCase(Locale.ROOT)
                    .contains(normalizedKeyword)) {
                matches.add(product);
            }
        }

        return matches;
    }
}
```

Only repositories needing this extension extend the fragment interface:

```java
public interface ProductRepository
        extends BaseKeyValueRepository<Product, String>, ProductSearchExtension {
}
```

Spring Data combines the fragment implementation with the base repository in the proxy. Fragments are discovered by naming and package conventions, or can be registered via the appropriate fragment contribution mechanism. This keeps the base class lean and adds functionality only to repositories that need it.

The search example above iterates over Products in the keyspace and matches names in memory. This fits illustrating a fragment with a Map store and small datasets; for large datasets, use a query suited to the adapter or a dedicated search index instead of scanning the entire keyspace.

## 5. Customizing repositoryFactoryBeanClass

`repositoryFactoryBeanClass` is used when you need to change how the repository factory is created. KeyValue's default FactoryBean is `KeyValueRepositoryFactoryBean`, a subclass of `RepositoryFactoryBeanSupport`.

`KeyValueRepositoryFactoryBean` receives the repository interface via its constructor and is configured with `KeyValueOperations`, a query creator, and a `RepositoryQuery` type. It creates `KeyValueRepositoryFactory`, which then builds the repository proxy.

You can subclass this FactoryBean and provide a specialized repository factory:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.repository.support.KeyValueRepositoryFactory;
import org.springframework.data.keyvalue.repository.support.KeyValueRepositoryFactoryBean;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.RepositoryQuery;
import org.springframework.data.repository.query.parser.AbstractQueryCreator;

public class CustomKeyValueRepositoryFactoryBean<
        T extends Repository<S, ID>, S, ID>
        extends KeyValueRepositoryFactoryBean<T, S, ID> {

    public CustomKeyValueRepositoryFactoryBean(
            Class<? extends T> repositoryInterface
    ) {
        super(repositoryInterface);
    }

    @Override
    protected KeyValueRepositoryFactory createRepositoryFactory(
            KeyValueOperations operations,
            Class<? extends AbstractQueryCreator<?, ?>> queryCreator,
            Class<? extends RepositoryQuery> repositoryQueryType
    ) {
        return new CustomKeyValueRepositoryFactory(
                operations,
                queryCreator,
                repositoryQueryType
        );
    }
}
```

The custom FactoryBean creates a custom factory:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.repository.support.KeyValueRepositoryFactory;
import org.springframework.data.repository.core.RepositoryMetadata;
import org.springframework.data.repository.query.RepositoryQuery;
import org.springframework.data.repository.query.parser.AbstractQueryCreator;

public class CustomKeyValueRepositoryFactory extends KeyValueRepositoryFactory {

    public CustomKeyValueRepositoryFactory(
            KeyValueOperations operations,
            Class<? extends AbstractQueryCreator<?, ?>> queryCreator,
            Class<? extends RepositoryQuery> repositoryQueryType
    ) {
        super(operations, queryCreator, repositoryQueryType);
    }

    @Override
    protected Class<?> getRepositoryBaseClass(RepositoryMetadata metadata) {
        if (BaseKeyValueRepository.class.isAssignableFrom(
                metadata.getRepositoryInterface())) {
            return BaseKeyValueRepositoryImpl.class;
        }

        return super.getRepositoryBaseClass(metadata);
    }
}
```

This example demonstrates having the factory choose a base class based on repository interface metadata. Repositories extending `BaseKeyValueRepository` use `BaseKeyValueRepositoryImpl`; other repositories continue using the KeyValue factory's default base class.

Registering the custom FactoryBean:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.product.repository",
        repositoryFactoryBeanClass = CustomKeyValueRepositoryFactoryBean.class
)
public class KeyValueConfiguration {
}
```

In this configuration, there is no need to also set a global `repositoryBaseClass`, because the custom factory already selects the base class from metadata. Setting a global base class may prevent the per-repository selection policy from being the sole source of truth.

## 6. What Can a Custom FactoryBean Intervene In?

A custom FactoryBean can supply a specialized factory to alter deeper parts of repository creation. Depending on requirements and the Spring Data version's API, the factory can customize:

- How the base class is chosen from `RepositoryMetadata`.
- The query lookup strategy and how query methods are resolved.
- The query creator or `RepositoryQuery` type used.
- Repository fragments contributed to the proxy.
- Supporting components for repository creation and invocation handling.

For KeyValue, `KeyValueRepositoryFactoryBean` provides hooks such as `createRepositoryFactory(KeyValueOperations, queryCreator, repositoryQueryType)`, along with setters to configure `KeyValueOperations`, query creator, and query type. `KeyValueRepositoryFactory` offers extension points such as `getRepositoryBaseClass(...)` and `getRepositoryFragments(...)`.

When replacing the query creator, ensure the query engine can handle the criteria produced by that creator. When adding a repository fragment, the repository interface must also expose the corresponding methods so callers can invoke them through the proxy.

## 7. Choosing the Right Extension Level

| Requirement | Suitable mechanism |
|---|---|
| Add a shared method for all repositories | `repositoryBaseClass` |
| Change shared `save`, `delete`, or `findById` implementation | Custom base class, overriding needed methods |
| Add functionality to selected repositories | Repository fragments |
| Choose different base classes based on repository metadata | Custom factory and `repositoryFactoryBeanClass` |
| Change query factory, query type, or proxy creation | Custom factory bean/factory |
| Only change query creator or query engine in Map repositories | Use the dedicated attributes on `@EnableMapRepositories` if sufficient |

Do not customize the FactoryBean just to add a single business method. The deeper the extension level, the more Spring Data internals you must maintain and verify for compatibility during upgrades.

## 8. Common Pitfalls

**Confusing `repositoryBaseClass` with the repository interface.** This attribute takes the target implementation class, not an interface like `ProductRepository`.

**Missing the constructor required by the factory.** For KeyValue, a base class extending `SimpleKeyValueRepository` needs a constructor compatible with `EntityInformation<T, ID>` and `KeyValueOperations`.

**Forgetting `@NoRepositoryBean` on the generic interface.** Spring may try to instantiate a repository directly for the intermediate interface that lacks a concrete entity type.

**Choosing a base class incompatible with the repository contract.** The base class must implement the methods on the repository interface or let corresponding fragments/aspects handle them.

**Using a custom base class for a feature belonging to one repository.** This forces every repository under the configuration scope to carry unnecessary behavior. Use a fragment for localized features.

**Extending the wrong store's FactoryBean.** For Map repositories, use `KeyValueRepositoryFactoryBean` or a KeyValue-compatible subclass, not a JPA or MongoDB FactoryBean.

**Overriding factory methods with the wrong signature.** Constructor signatures and `createRepositoryFactory(...)` must match the Spring Data KeyValue version in use. Check Javadoc and compile against the actual dependency.

**Customizing the query creator without updating the query engine.** The query engine must understand the generated criteria type; otherwise, repository creation may succeed while queries fail at runtime.

**Configuring base class selection in multiple places.** When both a global `repositoryBaseClass` and a custom factory selecting base classes are set, clarify which policy takes precedence. Avoid overlapping configurations that are hard to diagnose.

## 9. Implementation and Verification Workflow

When extending a repository, you can proceed in this order:

1. Determine whether the new behavior applies to all repositories or only some interfaces.
2. If shared across all, create a generic interface annotated with `@NoRepositoryBean` and a custom base class extending `SimpleKeyValueRepository`.
3. Keep a constructor accepting `EntityInformation` and `KeyValueOperations`, and delegate to the superclass constructor.
4. Set `repositoryBaseClass` on `@EnableMapRepositories`.
5. If you need to alter factory creation or select implementations by metadata, subclass `KeyValueRepositoryFactoryBean` and `KeyValueRepositoryFactory`.
6. Register the FactoryBean via `repositoryFactoryBeanClass`.
7. Verify that the repository interface actually extends the necessary extension interface.
8. Start the ApplicationContext to verify the repository proxy is created.
9. Call default CRUD methods, query methods, and custom methods to verify composition works.
10. Test behavior when entities do not exist, data is empty, and when the adapter throws errors.

## 10. Reference Documentation

- [Javadoc: EnableMapRepositories](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Javadoc: KeyValueRepositoryFactoryBean](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/support/KeyValueRepositoryFactoryBean.html)
- [Javadoc: KeyValueRepositoryFactory](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/support/KeyValueRepositoryFactory.html)
- [Javadoc: SimpleKeyValueRepository](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.html)
- [Spring Data Commons: Custom Repository Implementations](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/repositories/custom-implementations.html)
