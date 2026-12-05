# Repository Not Created Due to Scan Scope or Activation Configuration

## Context

When integrating Spring Data KeyValue into a Spring Boot application, a repository interface may compile normally but fail to appear as a Spring bean at startup. When that happens, a service injecting the repository encounters `NoSuchBeanDefinitionException` or `No qualifying bean of type ... available`.

For Map repositories, Spring Data must be activated with `@EnableMapRepositories` and must scan the exact package containing the repository interface. Repository scan scope is a separate configuration; the fact that an application has `@SpringBootApplication`, `@ComponentScan`, or an entity with `@KeySpace` does not automatically prove that the repository has been registered.

The `SPRING_DATA_KEY_VALUE` module focuses on entities, keyspaces, `KeyValueTemplate`, repositories, and the Map adapter. This guide walks through checking the activation annotation, package scanning, conditions for an interface to be recognized, template configuration, multiple application contexts, and how to diagnose cases where a repository bean is not created.

## 1. Distinguishing Component Scan and Repository Scan

Spring Boot uses component scan to find regular beans such as `@Component`, `@Service`, `@Controller`, and `@Configuration` classes. Spring Data uses repository configuration to find interfaces extending `Repository` and create implementation proxies for them.

The two mechanisms are related but not identical:

| Mechanism | Component Type Discovered | Common Configuration |
| --- | --- | --- |
| Component scan | Configuration classes, services, controllers, components | `@SpringBootApplication`, `@ComponentScan` |
| Repository scan | Spring Data repository interfaces | `@EnableMapRepositories` |
| Entity mapping | Domain types, IDs, keyspaces, and property metadata | Mapping context, `@Id`, `@KeySpace` |

`@ComponentScan` does not replace `@EnableMapRepositories`. Repository interfaces typically do not need `@Component` or `@Repository` to be created; the repository factory registers the bean based on the interface and its metadata.

Similarly, `@KeySpace("customers")` describes the namespace used to store the entity. This annotation does not enable repository scanning and does not cause an interface outside the scan scope to appear automatically.

## 2. Activating Map Repositories with @EnableMapRepositories

For the Map adapter, the annotation that activates the repository infrastructure is:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@SpringBootApplication
@EnableMapRepositories
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

`@EnableMapRepositories` registers the infrastructure needed to create Map repositories. Without this annotation or an equivalent configuration imported into the application context, a `CrudRepository` interface does not automatically become a Map repository.

Choose the annotation that matches the store. `@EnableJpaRepositories` activates JPA repository infrastructure, whereas `@EnableMapRepositories` is for the Map adapter. Using an annotation from another module can cause the repository to be handled by the wrong factory or not processed as a Map repository at all.

Place the annotation on a configuration class loaded by Spring into the context. It can be placed directly on the application class as in the example, or separated into its own `@Configuration` class. If the configuration class is outside the component scan scope and is not imported, the annotation on that class will not be processed.

## 3. Default Scan Scope

If neither `basePackages` nor `basePackageClasses` is declared, Spring Data uses the package of the class annotated with `@EnableMapRepositories` as the starting point for repository scanning.

Example package structure:

```text
com.example.application
├── KeyValueApplication.java
├── customer
│   ├── Customer.java
│   ├── CustomerRepository.java
│   └── CustomerService.java
└── order
    ├── Order.java
    └── OrderRepository.java
```

If `@EnableMapRepositories` is on `com.example.application.KeyValueApplication`, the default package covers the `customer` and `order` subpackages. If the annotation is on a configuration class in `com.example.config`, the default scope starts from `com.example.config`, which may not include `com.example.application.customer`.

This is a common cause: a developer looks at the package of `@SpringBootApplication` and assumes every repository is within the scope of `@EnableMapRepositories`, while the annotation is actually placed on a different configuration class.

## 4. Declaring Scan Packages Explicitly

You can specify packages using `basePackages`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = {
        "com.example.customer.repository",
        "com.example.order.repository"
})
class KeyValueRepositoryConfiguration {
}
```

The `value` attribute is an alias for `basePackages`, so you can write a shorter form:

```java
@EnableMapRepositories("com.example.customer.repository")
```

The package name must be a Java package, not a filesystem path. A valid example is `com.example.customer.repository`; forms like `src/main/java/com/example/...` or `com/example/...` are not valid package values.

When a repository is moved to a new package, update the scan configuration accordingly. An interface may still compile even if the new package is already outside the scan scope.

## 5. Using basePackageClasses to Avoid Package Strings

`basePackageClasses` lets you specify a class as a marker. Spring uses that class's package as the scan package:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = CustomerRepository.class)
class CustomerRepositoryConfiguration {
}
```

This approach makes package refactoring safer because the compiler checks the marker class. You can create a dedicated marker class if you do not want the configuration to depend directly on a repository interface:

```java
package com.example.customer.repository;

public final class CustomerRepositoryPackage {
    private CustomerRepositoryPackage() {
    }
}
```

Then:

```java
@EnableMapRepositories(basePackageClasses = CustomerRepositoryPackage.class)
```

When there are multiple independent repository packages, pass multiple marker classes or multiple package strings according to the application structure.

## 6. Checking That the Repository Interface Qualifies

The repository scanner looks for interfaces belonging to the Spring Data Repository hierarchy. A typical interface can extend `CrudRepository`:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {
}
```

Check the following points:

- The interface extends `Repository<T, ID>` or a sub-interface such as `CrudRepository<T, ID>`.
- Type `T` is a concrete domain type, not an unresolved generic parameter.
- Type `ID` matches the type of the entity's `@Id` property.
- The repository is located in a package scanned by `@EnableMapRepositories`.
- The repository is not excluded by a filter.
- The interface is not a nested repository disabled by default configuration.

`@Repository` on an interface is not a substitute for extending `Repository` and does not replace `@EnableMapRepositories`.

## 7. Generic Base Repositories and @NoRepositoryBean

An application can create a base interface to share methods:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends CrudRepository<T, ID> {

    // Common methods shared by concrete repositories.
}
```

The concrete repository declares the domain and ID types:

```java
public interface CustomerRepository
        extends BaseKeyValueRepository<Customer, String> {
}
```

`@NoRepositoryBean` tells Spring Data that the generic base interface is not a standalone repository bean. Without this annotation, the scanner may try to create a repository from an interface without a concrete domain type, leading to initialization errors or generic resolution errors. Place the annotation on the shared base interface and let concrete domain interfaces extend it.

## 8. Nested Repositories Are Not Scanned by Default

`@EnableMapRepositories` has a `considerNestedRepositories` attribute, which defaults to `false`. If a repository interface is declared nested inside a class, the scanner may skip it under the default configuration.

Example:

```java
public class CustomerPersistenceTypes {

    public interface Repository
            extends CrudRepository<Customer, String> {
    }
}
```

If you genuinely need this structure, you can enable it:

```java
@EnableMapRepositories(
        basePackageClasses = CustomerPersistenceTypes.class,
        considerNestedRepositories = true)
```

Typically, top-level repositories are easier to find, easier to test, and less dependent on configuration. Enable nested scanning only when there is a clear code organization reason.

## 9. Checking includeFilters and excludeFilters

`@EnableMapRepositories` supports include/exclude filters. A filter can cause a repository to be skipped even when the package is right.

Example of excluding an interface by name:

```java
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.FilterType;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example",
        excludeFilters = @ComponentScan.Filter(
                type = FilterType.REGEX,
                pattern = "com\\.example\\.legacy\\..*"))
class FilteredKeyValueRepositoryConfiguration {
}
```

When a repository is not created, inspect all filters in the configuration and related meta/configuration annotations. An overly narrow include filter may allow only one group of repositories; an exclude filter may exclude an unexpected subpackage.

Do not add filters to "fix" scanning before determining whether the repository actually needs to be included. Filters only adjust the candidate set; they do not fix domain mapping errors or missing dependencies.

## 10. Configuring the Referenced KeyValueTemplate

Map repositories require a corresponding `KeyValueOperations`/`KeyValueTemplate` to perform CRUD operations. `@EnableMapRepositories` has a `keyValueTemplateRef` attribute, which defaults to referencing the bean named `keyValueTemplate`.

If using a custom template, the bean name and the reference attribute must match:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackageClasses = CustomerRepository.class,
        keyValueTemplateRef = "customerKeyValueTemplate")
class CustomerRepositoryConfiguration {

    @Bean("customerKeyValueTemplate")
    KeyValueTemplate customerKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

If `keyValueTemplateRef` points to a name with no corresponding bean, the repository may be discovered, but repository bean creation will fail due to the missing dependency. This is a different situation from package scanning failing to find the interface.

When using the default Map repository infrastructure configuration, there is no need to create an extra template manually unless required. When overriding the template, ensure the adapter and template have a clear lifecycle, and avoid creating two separate Map stores that cause the repository and services to see different data.

## 11. Distinguishing "Repository Not Found" from "Repository Creation Failed"

The two error groups usually have different symptoms:

| Symptom | Likely Cause | Direction to Check |
| --- | --- | --- |
| No bean named `customerRepository` and logs report 0 repositories found | Scan does not cover the package, annotation is not loaded, or filter excludes the interface | Check `@EnableMapRepositories`, base packages, and scanning logs |
| No repository bean, but logs report the interface was discovered | Repository bean definition may not have finished registering or a different context is being inspected | Inspect earlier startup errors, factory configuration, and application context |
| `NoSuchBeanDefinitionException` for `KeyValueTemplate`/`KeyValueOperations` | Missing template bean or wrong `keyValueTemplateRef` | Check bean name and adapter/template configuration |
| `UnsatisfiedDependencyException` when creating repository | Missing dependency of factory, template, or mapping bean | Read the deepest root cause in the stack trace |
| Repository bean exists, but calling a query fails | Error in query creator, entity metadata, property, or adapter | Check domain mapping and query method |
| Only custom method is missing | Fragment implementation not discovered or wrong postfix/package | Check repository fragment and `repositoryImplementationPostfix` |

Do not conclude that scanning is wrong solely from an injection failure message. Determine whether the repository interface was discovered and whether the bean definition was created successfully.

## 12. Component Scan Not Loading Repository Configuration

Another mistake is placing `@EnableMapRepositories` on a `@Configuration` class that lies outside the component-scanned packages and is not imported.

Example:

```text
com.example.app
├── Application.java                 (@SpringBootApplication)
└── customer
    └── CustomerRepository.java

com.example.persistence
└── KeyValueRepositoryConfig.java    (@Configuration, @EnableMapRepositories)
```

If component scan starts from `com.example.app`, the configuration class in `com.example.persistence` may not be loaded. In that case, `@EnableMapRepositories` on that class has no effect because the configuration class has not joined the application context.

You can fix this in one of the following ways:

- Place the configuration class in a subpackage of the application root.
- Import the configuration explicitly using `@Import(KeyValueRepositoryConfig.class)`.
- Adjust `@ComponentScan` to cover the configuration package, if appropriate for the application structure.
- Place `@EnableMapRepositories` directly on the application class.

Do not widen component scanning across the entire root package indiscriminately if doing so pulls in unrelated beans or creates configuration conflicts.

## 13. Multiple @EnableMapRepositories and Multiple Application Contexts

When an application has multiple repository configurations, check the package boundaries between them:

- Two configurations scanning the same package may try to register the same repository bean, causing duplicate bean definitions or depending on bean overriding policies.
- Two configurations using different templates may accidentally create two repositories for the same domain that access two different stores.
- In parent/child context applications, a repository bean created in a child context cannot be looked up upward by beans in the parent context. The child context can see the parent's beans, but the parent cannot see beans that exist only in the child.
- If a repository is created only in a test context or a separate profile, the production context may not have the corresponding bean.
- A configuration class carrying `@EnableMapRepositories` may be disabled by `@Profile`, `@Conditional`, or another configuration condition; in that case, the annotation is not applied in the current context.

Assign each repository package to a clear configuration, verify the referenced template, and check the exact context where the service is created.

## 14. Entity Mapping Is Not a Repository Scan Condition

Repository interfaces are discovered via the repository scanner and marker interfaces. The mapping context processes entity metadata when the repository is configured and used.

Entity example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;

    protected Customer() {
    }

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }
}
```

`@KeySpace` specifies the keyspace for the data and `@Id` marks the identifier property. Missing or misconfigured metadata can cause errors during save/read operations, but it should not be confused with package scanning: the repository interface can still be registered even if mapping operations fail later.

If `@KeySpace` is not declared, default keyspace behavior depends on the Spring Data KeyValue mapping strategy and the version in use. Check mapping metadata rather than adding annotations to the repository to try to fix a scan error.

## 15. Dependencies and Versions

To use Map repositories, the runtime classpath must include a Spring Data KeyValue version compatible with the application's Spring Data Commons. `@EnableMapRepositories`, `MapKeyValueAdapter`, and related classes belong to the Spring Data KeyValue module.

Points to check:

- The `org.springframework.data:spring-data-keyvalue` dependency is on the compile/runtime classpath.
- A Spring Data KeyValue version from a different release train than the Spring Data Commons managed by Spring Boot is not being forced.
- Multiple versions of `spring-data-commons` or `spring-data-keyvalue` are not mixed in the dependency graph.
- `org.springframework.data.map.repository.config.EnableMapRepositories` is imported correctly.
- For a custom repository factory or template, ensure the API used exists in the project's version.

If the annotation fails to resolve at compile time, it is usually a dependency/import or version issue. If the annotation compiles but no repository bean exists, move on to checking configuration loading and package scanning.

## 16. Diagnosing with Repository Scanning Logs

During application startup, Spring Data logs the bootstrapping and repository scanning process. Temporarily raise the log level:

```yaml
logging:
  level:
    org.springframework.data.repository.config: DEBUG
    org.springframework.data.keyvalue: DEBUG
    org.springframework.context.annotation.ClassPathScanningCandidateComponentProvider: TRACE
```

Look for the following information:

- Was the repository infrastructure activated?
- Which package did scanning start from?
- How many repository interfaces were discovered?
- Which interfaces were skipped because they were not candidates or were excluded by filters?
- Did an error occur while creating the repository bean after the interface was discovered?

TRACE logging can be very verbose; enable it only during diagnosis and turn it back off once the cause is found. Do not leave it enabled long-term in production unless necessary.

## 17. Inspecting Beans in the ApplicationContext

You can directly check the bean names and repository type:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

@SpringBootTest
class CustomerRepositoryRegistrationTest {

    @Autowired
    private ApplicationContext context;

    @Test
    void registersCustomerRepository() {
        String[] beanNames = context.getBeanNamesForType(CustomerRepository.class);

        assertThat(beanNames).isNotEmpty();
        assertThat(context.getBean(CustomerRepository.class)).isNotNull();
    }
}
```

This test confirms that the repository bean is present in the right application context. If you need to verify data wiring, add a test that saves and loads an entity:

```java
@Autowired
private CustomerRepository customers;

@Test
void repositoryCanStoreAndLoadCustomer() {
    Customer customer = new Customer("customer-42", "an@example.com");

    customers.save(customer);

    assertThat(customers.findById("customer-42")).isPresent();
}
```

The save/load test helps separate bean registration errors from adapter or entity mapping errors. Use an isolated context and store so tests do not depend on data from other tests.

## 18. Troubleshooting Checklist When a Repository Is Not Created

Follow these steps in order to narrow down the issue quickly:

1. Confirm the error is actually a missing repository bean, not an error when invoking a method.
2. Check whether `@EnableMapRepositories` is placed on a configuration class that is being loaded.
3. Determine the package of the class carrying the annotation.
4. Verify the repository package is covered by `basePackages`/`basePackageClasses` or the default package.
5. Check `includeFilters`, `excludeFilters`, and `considerNestedRepositories`.
6. Verify the interface extends `Repository`/`CrudRepository` with concrete domain and ID types.
7. Check that generic base interfaces have `@NoRepositoryBean`.
8. Confirm `keyValueTemplateRef` points to an existing bean.
9. Check the active application context and profile.
10. Read the root cause when a repository bean definition is discovered but initialization fails.
11. Inspect the dependency tree and Spring Data version.
12. Write a context test to confirm the bean is registered and save/read operations work.

## 19. Minimal Complete Configuration Example

A simple structure can use the application class as the activation point and a marker class for package scanning:

```text
com.example.keyvalue
├── KeyValueApplication.java
└── customer
    ├── Customer.java
    └── CustomerRepository.java
```

Application:

```java
package com.example.keyvalue;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.data.map.repository.config.EnableMapRepositories;

import com.example.keyvalue.customer.CustomerRepository;

@SpringBootApplication
@EnableMapRepositories(basePackageClasses = CustomerRepository.class)
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

Repository:

```java
package com.example.keyvalue.customer;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {
}
```

This configuration explicitly specifies the package to scan, avoiding reliance on the default package. If the repository is moved to another package, the marker class moving with the repository allows the compiler and refactoring tools to update the reference.

## Conclusion

When Spring Data KeyValue does not create a repository bean, you need to separately verify repository infrastructure activation, package scan scope, interface candidate eligibility, and `KeyValueTemplate` wiring. `@EnableMapRepositories` is the activation point for Map repositories; when no package is declared, the scanner uses the package of the annotated class as its starting point. `basePackages` or `basePackageClasses` helps configure the scope explicitly.

Distinguish repository scanning from component scanning and entity mapping. Check nested repositories, filters, generic base interfaces, multiple application contexts, `keyValueTemplateRef`, and dependencies/versions. Repository scanning logs together with context tests will show whether the interface was never discovered or the repository bean was discovered but failed during initialization.

## References

- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data Commons — Repository Configuration](https://docs.spring.io/spring-data/commons/reference/repositories/create-instances.html)
- [Spring Boot — Structuring Your Code](https://docs.spring.io/spring-boot/reference/using/structuring-your-code.html)
