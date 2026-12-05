# Configuring Scan Scope and Custom Implementation Lookup Conventions

Spring Data creates Repository proxies from interfaces discovered within the configured scan scope. When a Repository needs additional custom behavior, Spring Data must also locate the right fragment implementation or custom implementation class by naming convention. Therefore, scan scope configuration and implementation naming conventions directly govern how a Repository is instantiated and composed.

In `SPRING_DATA_KEY_VALUE`, `@EnableMapRepositories` enables Repository infrastructure for the Map adapter. The `basePackages` or `basePackageClasses` attribute specifies where to look for Repository interfaces; `repositoryImplementationPostfix` defines the default suffix used when looking up custom implementation classes. Proper configuration allows Spring to wire the Repository interface, custom fragments, `KeyValueTemplate`, and adapter into a usable proxy bean.

## 1. What Does the Repository Scanner Look For?

When the ApplicationContext starts up, the repository infrastructure scans configured packages for matching interfaces. For each recognized Repository, Spring Data creates a factory bean and a runtime proxy. The proxy combines base CRUD functionality, query methods, and custom fragments if present.

Example package structure:

```text
com.example.store
├── config
│   └── KeyValueRepositoryConfiguration.java
├── customer
│   ├── Customer.java
│   ├── repository
│   │   ├── CustomerRepository.java
│   │   ├── CustomerSearch.java
│   │   └── CustomerSearchImpl.java
│   └── service
│       └── CustomerService.java
└── order
    ├── Order.java
    └── repository
        └── OrderRepository.java
```

If configured to scan `com.example.store.customer.repository`, the scanner finds `CustomerRepository` in that package. It does not automatically register `OrderRepository` in another package if that package lies outside the scan scope.

Scan scope should be chosen deliberately. Scanning too narrowly leaves Repositories unregistered; scanning too broadly can accidentally register Repositories belonging to other modules or backends.

## 2. Selecting Packages with `basePackages`

`basePackages` accepts one or more package names to scan. For example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = {
                "com.example.store.customer.repository",
                "com.example.store.order.repository"
        }
)
public class MapRepositoryConfiguration {
}
```

In this example, Spring Data searches for Map Repositories in the two declared packages. You can use `value` as an alias for `basePackages`:

```java
@EnableMapRepositories("com.example.store.customer.repository")
```

Do not declare both `value` and `basePackages` with different package sets at the same time. Pick one style to keep the configuration clear and maintainable.

### When to Use Multiple Packages?

Use multiple packages when Repository groups belong to different bounded contexts or entity groups yet share the same Map repository configuration. If each group needs a different `KeyValueTemplate` or adapter, consider separate repository configurations, each with non-overlapping scan scopes referencing the appropriate template.

## 3. Selecting Packages with `basePackageClasses`

Instead of specifying package names as strings, you can use `basePackageClasses`. Spring Data uses the package containing each specified class as a scanning starting point.

Example creating a marker class:

```java
package com.example.store.customer.repository;

public final class CustomerRepositoryPackage {
    private CustomerRepositoryPackage() {
    }
}
```

Configuration:

```java
import com.example.store.customer.repository.CustomerRepositoryPackage;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = CustomerRepositoryPackage.class)
public class CustomerMapRepositoryConfiguration {
}
```

Advantages of this approach:

- Avoids typos in string package names.
- IDEs can assist with package and class refactoring.
- Marker classes make it clear which package is configured for scanning.
- Avoids referencing a concrete Repository interface in configuration solely for its package.

You can pass multiple marker classes to scan multiple packages. Each marker should live in the package representing the group of Repositories to register.

## 4. Default Scope When No Package Is Declared

If neither `basePackages` nor `basePackageClasses` is specified, Spring Data typically uses the package of the configuration class annotated with `@EnableMapRepositories` as the root package to scan.

For example, if the configuration lives in `com.example.store.config`, the default scope starts from that package according to the scanner mechanism. If the Repository lives in `com.example.store.customer.repository`, that package may fall outside the default scope depending on package layout and how the scanner searches.

To avoid depending on the configuration class's location, declare packages explicitly or use a marker class when Repositories live in other packages. When moving a configuration class, recheck the scan scope so Repositories do not disappear or get registered twice.

## 5. Filtering Interfaces with Include and Exclude Filters

Beyond packages, repository scanning configuration can use `includeFilters` and `excludeFilters` to restrict which interfaces are considered. The filter mechanism works like Spring component scanning.

Example excluding a group of Repositories with a custom annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface DoNotRegisterMapRepository {
}
```

```java
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.FilterType;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.store",
        excludeFilters = @ComponentScan.Filter(
                type = FilterType.ANNOTATION,
                classes = DoNotRegisterMapRepository.class
        )
)
public class MapRepositoryConfiguration {
}
```

Repository interfaces annotated with `@DoNotRegisterMapRepository` will be excluded from this scan. Common filter types include:

| Filter type | Selection method |
|---|---|
| `ANNOTATION` | Selects by annotation on the interface |
| `ASSIGNABLE_TYPE` | Selects by specific type or interface |
| `REGEX` | Selects by regular expression on class name |
| `ASPECTJ` | Selects by AspectJ type pattern |
| `CUSTOM` | Uses an application-implemented filter |

Filters are useful when one package holds multiple Repository groups and only one group belongs to the current configuration. However, many complex filters make configuration hard to understand; when possible, split packages by backend or bounded context first.

## 6. Nested Repositories Inside Classes

By default, the Repository scanner does not necessarily register Repository interfaces nested inside classes. The `considerNestedRepositories` attribute enables considering nested Repository interfaces.

Example:

```java
import org.springframework.data.repository.CrudRepository;

public class CustomerRepositories {

    public interface InternalCustomerRepository
            extends CrudRepository<Customer, String> {
    }
}
```

If an application genuinely organizes Repositories this way, you can configure:

```java
@EnableMapRepositories(
        basePackages = "com.example.store.customer",
        considerNestedRepositories = true
)
```

In most applications, top-level Repositories are easier to locate and maintain. Enable `considerNestedRepositories` only when intentionally using nested interfaces and after verifying scanner results.

## 7. Default Implementation Suffix Convention

Spring Data uses naming conventions to find custom implementation classes. In Repository configuration, `repositoryImplementationPostfix` defines the suffix appended to the interface/fragment name when looking up the implementation. The default value is typically `Impl`.

Example fragment interface:

```java
import java.util.List;

public interface CustomerSearch {
    List<Customer> searchByNamePrefix(String prefix);
}
```

Implementation using the default suffix:

```java
public class CustomerSearchImpl implements CustomerSearch {

    @Override
    public List<Customer> searchByNamePrefix(String prefix) {
        // Implement a custom query appropriate for the adapter.
        throw new UnsupportedOperationException("Implement the adapter-specific query");
    }
}
```

With interface name `CustomerSearch`, Spring Data looks for an implementation class named `CustomerSearchImpl` within the package scope used for custom implementation discovery.

You can change the suffix:

```java
@EnableMapRepositories(
        basePackages = "com.example.store.customer.repository",
        repositoryImplementationPostfix = "CustomImpl"
)
```

With this configuration, the corresponding implementation must be named `CustomerSearchCustomImpl`. If the class is still named `CustomerSearchImpl`, Spring Data will not find it under the new suffix convention.

Keep the suffix consistent across all Repositories sharing the same configuration. Changing the suffix changes the class lookup convention; you must rename corresponding implementations or retain the previous configuration.

## 8. Recommended Custom Repository Fragment Pattern

In modern Spring Data, the flexible way to extend is to separate custom behavior into a fragment interface and its own implementation. The main Repository extends both the CRUD interface and the fragment.

```java
import java.util.List;

public interface CustomerSearch {
    List<Customer> searchByNamePrefix(String prefix);
}
```

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String>, CustomerSearch {
}
```

```java
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;

public class CustomerSearchImpl implements CustomerSearch {

    private final KeyValueOperations operations;

    public CustomerSearchImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public List<Customer> searchByNamePrefix(String prefix) {
        // Build and execute the query according to the KeyValue adapter's capabilities.
        // The concrete implementation depends on the query abstraction in use.
        throw new UnsupportedOperationException("Implement the adapter-specific query");
    }
}
```

When Spring Data creates `CustomerRepository`, repository composition wires the `CustomerSearch` fragment to the `CustomerSearchImpl` implementation. CRUD remains handled by the base repository; `searchByNamePrefix` is routed to the fragment implementation.

The name `CustomerSearchImpl` follows the default `Impl` suffix. If `repositoryImplementationPostfix = "CustomImpl"` is configured, the class must be renamed to `CustomerSearchCustomImpl`.

A fragment implementation can inject `KeyValueOperations`, other Repositories, or appropriate service beans. If using `KeyValueOperations` directly, the implementation must pass the proper keyspace, entity type, and query supported by the adapter.

## 9. Legacy Repository-Bound Implementation Pattern

Spring Data also supports a custom implementation convention tied directly to the Repository interface name. For example:

```java
import java.util.List;

public interface CustomerRepositoryCustom {
    List<Customer> searchByNamePrefix(String prefix);
}
```

Implementation using the default suffix convention:

```java
import java.util.List;

public class CustomerRepositoryImpl implements CustomerRepositoryCustom {
    @Override
    public List<Customer> searchByNamePrefix(String prefix) {
        // Implement the custom query for the adapter in use.
        throw new UnsupportedOperationException("Implement the custom query");
    }
}
```

Main Repository extending the custom interface:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String>, CustomerRepositoryCustom {
}
```

In the legacy model, a dedicated custom interface is extended by the main Repository, while the implementation class is named after the main Repository plus the suffix. For example, `CustomerRepository` pairs with `CustomerRepositoryImpl`.

This pattern can work in legacy projects, but when a Repository has multiple independent extensions, separate fragments provide better separation of concerns and reuse. Avoid mixing multiple implementations with the same name or combining legacy conventions and fragments without understanding repository composition precedence.

## 10. Package Placement of Fragments and Implementations

Spring Data must find the implementation by naming convention. An easy-to-control layout is placing the fragment interface and its implementation class in the same package or a nearby subpackage of the main Repository.

Example:

```text
com.example.store.customer.repository
├── CustomerRepository.java
├── CustomerSearch.java
└── CustomerSearchImpl.java
```

If the implementation is placed in a completely different package, the scanner might not discover it under default conventions. When separating packages is necessary, check the implementation lookup mechanism of your Spring Data version and consider registering the bean explicitly according to conventions recognized by repository composition.

Do not change packages or implementation suffixes without testing ApplicationContext startup. A Repository might still be created if a fragment fails to compose, but calling the custom method will fail with a missing implementation error.

## 11. Distinguishing Fragment Implementations from Custom Base Repository Classes

These two mechanisms solve different needs:

| Mechanism | Scope of impact | Purpose |
|---|---|---|
| Custom repository fragment | A specific group of Repositories or Repositories explicitly extending the fragment | Adds a specialized set of methods |
| Custom repository base class | Repositories configured by the factory to use that base class | Changes or adds shared foundational behavior |

If you only need to add a customer-specific search method, a fragment is the right choice. If you want to alter common behavior across many Repositories, you may need a custom base class and corresponding factory configuration. Do not use a fragment as a substitute for a base class when the actual requirement is changing base CRUD behavior across all repositories.

## 12. Combining Scan Scope with `keyValueTemplateRef`

Scan scope determines which Repository interfaces get registered; `keyValueTemplateRef` determines which template is used for that Repository group. These two settings are independent, yet must align with the storage architecture.

Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackageClasses = CustomerRepositoryPackage.class,
        keyValueTemplateRef = "customerMapTemplate",
        repositoryImplementationPostfix = "Impl"
)
public class CustomerMapRepositoryConfiguration {

    @Bean
    public KeyValueTemplate customerMapTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

In this example:

- `basePackageClasses` identifies the package containing Customer Repositories.
- `keyValueTemplateRef` selects the `customerMapTemplate` bean.
- `repositoryImplementationPostfix` keeps the implementation suffix as `Impl`.
- The template uses `MapKeyValueAdapter` as an in-memory backend.

When there are multiple `@EnableMapRepositories` configurations, avoid overlapping scan packages unless registration is deliberately controlled. Each Repository group must reference the right template; changing `keyValueTemplateRef` does not automatically change package scanning or custom implementation lookup conventions.

## 13. Common Configuration Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Repository cannot be injected | Package is outside scan scope | Check `basePackages`, `basePackageClasses`, and configuration class package |
| Repository registered twice or bean conflict | Multiple configurations scan overlapping packages | Narrow packages or split configurations cleanly by group |
| CRUD works but custom method fails | Fragment implementation not discovered or not composed | Check interface name, suffix, and implementation package |
| Changed suffix but old implementation kept old name | `repositoryImplementationPostfix` does not match class name | Align configuration and class name, e.g., `SearchCustomImpl` |
| Custom fragment is not invoked | Main Repository does not extend fragment interface | Check the Repository's `extends` clause |
| Nested Repository is not created | `considerNestedRepositories` is not enabled | Enable the attribute if genuinely using nested interfaces |
| Repository uses wrong Map template | `keyValueTemplateRef` points to another bean | Check bean name and corresponding repository configuration |
| Custom query runs but returns wrong data | Fragment uses wrong keyspace or query unsupported by adapter | Check `KeyValueOperations`, keyspace, and query capabilities |

When debugging, verify in order: whether the scanner found the interface, whether the proxy was created, whether the fragment was composed, and whether the right template was selected. These four steps distinguish scanning issues from implementation or storage issues.

## 14. Testing Repository Configuration

A test that boots the ApplicationContext can confirm that the repository scanner and factory create the beans. Then invoke both CRUD and custom methods to verify components are composed properly.

Testing checklist:

1. Repositories inside declared packages are registered and injected successfully.
2. Repositories outside the scan scope are not unintentionally registered.
3. Marker classes in `basePackageClasses` still point to the right package after refactoring.
4. Include/exclude filters select the expected Repository interfaces.
5. Nested Repositories are registered only when allowed by configuration.
6. Custom fragment implementations are found with the configured suffix.
7. Main Repositories extend the fragment interface and can call custom methods.
8. With multiple configurations, each Repository is wired to the correct `KeyValueTemplate`.
9. A save/read operation through the proxy confirms the expected adapter is used.

Unit tests for a fragment can mock `KeyValueOperations` to verify isolated logic. Only integration tests with an ApplicationContext and `MapKeyValueAdapter` verify package scanning, repository composition, and the real call path. Tests with Map prove in-memory behavior only, not durability after process shutdown.

## 15. Key Takeaways

- `@EnableMapRepositories` defines the packages to scan and activates infrastructure for creating Map Repository proxies.
- `basePackages` uses string package names; `basePackageClasses` uses marker classes to avoid package refactoring issues.
- Without an explicit package, Spring Data usually scans from the package of the annotated configuration class.
- Include/exclude filters and `considerNestedRepositories` help control which interfaces are registered.
- `repositoryImplementationPostfix` usually defaults to `Impl`; changing the suffix requires updating implementation class names to match.
- The custom repository fragment pattern separates the extension interface and its implementation; the main Repository must extend the fragment interface.
- The repository-bound implementation pattern is a legacy convention still seen in older projects; fragments generally scale and extend more cleanly when multiple customizations exist.
- Scan scope, implementation naming convention, and `keyValueTemplateRef` are three separate settings; verify all three when a Repository misbehaves.
