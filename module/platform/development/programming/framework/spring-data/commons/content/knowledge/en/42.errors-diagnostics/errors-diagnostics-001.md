# Repository bean not created or scanned in the wrong package

## 1. "Cannot inject repository" has multiple causes

A service failing to receive a repository does not always mean the issue lies with the `@Repository` annotation. Spring Data might not have detected the interface, the repository configuration might not have been loaded, the factory might not be able to identify the store, or the bean might have been registered but failed during query creation or mapping initialization.

In the Errors and diagnostics chapter of Spring Data Commons, the goal is to pinpoint the exact stage of failure:

```text
Class is on the runtime classpath
    -> repository configuration is loaded
    -> interface is detected within the scan scope
    -> matching module/factory is determined
    -> bean definition is registered
    -> repository proxy and required components are created
    -> dependency injection selects the bean
    -> method executes against the store
```

These steps may happen eagerly or be deferred depending on configuration. The existence of a bean definition does not prove the repository is fully initialized, and successful injection does not prove that the connection or every query is valid.

Spring Data Commons provides the Repository model and shared configuration mechanism. Specific repository creation infrastructure, mapping, transactions, and querying still depend on the module such as JPA, MongoDB, JDBC, or R2DBC.

## 2. Classify symptoms before fixing

| Symptom | What to check | What not to conclude immediately |
| --- | --- | --- |
| No qualifying bean of the repository type | Interface is not registered, wrong context, or wrong injection type | Definitely missing `@Repository` |
| `UnsatisfiedDependencyException` on a service | A dependency is unsatisfied; read the underlying cause | The service itself is the root cause |
| `BeanCreationException` tied to the repository | Bean creation or a related component failed | The package was definitely not scanned |
| Query creation or property path error | The interface was likely detected, but the method is invalid | Scan packages need to be broadened |
| JPA error about an unmanaged entity | The entity does not belong to the selected entity manager factory's mapping or the model is wrong | The repository has no bean definition |
| Multiple matching beans | Dependency injection cannot select a single bean | No repository was created |
| Bean name conflict on startup | Configurations or interfaces generate beans with the same name | Enabling bean overriding is a complete fix |

`NoSuchBeanDefinitionException` and `NoUniqueBeanDefinitionException` represent two different situations. The first lacks a matching bean; the second has too many candidates. Adding more scanning when multiple beans already exist can make the error more complicated.

For deeply nested exceptions, read the cause chain and find the first point explaining the specific operation that failed. Do not stop at the line saying "could not create service" if the cause underneath points to a malformed derived query.

## 3. Understand how repository scan differs from component scan

### 3.1. A repository interface needs a factory, not just an annotation

Spring Data typically detects a repository interface by extending `Repository` or suitable interfaces such as `CrudRepository`, `JpaRepository`, or `MongoRepository`. Other declaration mechanisms such as `@RepositoryDefinition` also exist, but they still require the module's repository infrastructure.

Adding `@Repository` to a plain interface does not automatically generate an implementation for that interface. The repository proxy must be built by the corresponding factory.

A valid interface for JPA might look like:

```java
interface CustomerRepository extends JpaRepository<Customer, Long> {
    Optional<Customer> findByEmail(String email);
}
```

This snippet assumes `Customer` is a valid JPA entity with an ID of type `Long` and belongs to the entity manager factory used by the repository. Having this interface in the source code alone is not enough for the application to create the bean.

### 3.2. Component scan loads configurations and services

Component scan finds components such as services, controllers, and configuration classes. If the class containing `@EnableJpaRepositories` lies outside the scan scope and is not imported, that configuration will not participate in the context.

Thus there are two separate questions:

1. Is the repository configuration class loaded?
2. Once loaded, which packages does that class configure repository scanning for?

Fixing the second question has no effect if the configuration class has not been loaded.

### 3.3. Entity scan is a different scope

In JPA, repository scan and entity scan solve two different problems. Repository scan finds interfaces to create proxies; entity scan or persistence unit configuration determines the classes managed by the provider.

You may encounter a situation where the repository is detected, but its entity does not belong to the active entity manager factory. In that case, you need to check the mapping and entity configuration, not merely expand the repository scan scope.

For other modules, the mapping context and metadata are configured via their respective mechanisms. Do not blindly apply JPA's annotations or entity scanning rules to MongoDB or R2DBC.

## 4. Application package and default scope

In a typical Spring Boot application, the package containing the main application class is an important signal for auto-configuration scopes. A clear layout places the application class above feature packages:

```text
com.example.learning
    LearningApplication
    customer
        domain
        repository
        service
```

When repositories and models are moved to a package outside that tree, do not assume auto-configuration will still find them.

For example:

```text
com.example.learning.LearningApplication
com.example.customer.repository.CustomerRepository
com.example.customer.domain.Customer
```

Here, `com.example.customer` is not a subpackage of `com.example.learning`.

A common point of confusion in Spring Boot is that `scanBasePackages` on `@SpringBootApplication` adjusts component scan. It does not automatically mean repository scan and entity scan have been adjusted to the same list. When expanding the application to other packages, check these mechanisms separately.

Nor should you expand everything to an overly broad root package like `com.example` just to make the error disappear. An overly broad scope can pull in repositories from other modules, unintended configurations, or beans with conflicting names. You should identify the packages that actually belong to the configuration you intend to build.

## 5. Explicit configuration using type-safe markers

### 5.1. Separate example for JPA in Spring Boot

With the separated package layout above, the configuration can explicitly specify repositories and entities:

```java
@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(basePackageClasses = CustomerRepository.class)
@EntityScan(basePackageClasses = Customer.class)
class CustomerPersistenceConfiguration {
}
```

Imports are omitted in this example. `@EnableJpaRepositories` belongs to Spring Data JPA; `@EntityScan` is a Spring Boot support annotation, and you should use the import package appropriate for your application version.

This configuration class must be found by component scan or explicitly imported, for example:

```java
@SpringBootApplication
@Import(CustomerPersistenceConfiguration.class)
public class LearningApplication {

    public static void main(String[] args) {
        SpringApplication.run(LearningApplication.class, args);
    }
}
```

The example assumes the application already has a datasource, a JPA provider, and the necessary infrastructure configured. `@EnableJpaRepositories` does not automatically supply all infrastructure beans from a single repository interface.

`basePackageClasses` uses the packages of the passed types as the scan scope. You can use an actual repository as in the example or a marker placed in the corresponding package. This approach reduces package string typos during refactoring.

If the marker is placed in an overly broad parent package or a sibling package that does not contain the repository, the result can still be wrong. A marker is a way to specify scope, not an automatic guarantee that the scope is right.

### 5.2. Verify the model and annotations match the ecosystem

Example entity using Jakarta Persistence:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    private Long id;

    private String email;

    protected Customer() {
    }
}
```

JPA's ID annotation differs from `org.springframework.data.annotation.Id` commonly used in other mapping mechanisms. Importing an annotation with the same simple name does not mean the provider will manage it properly.

You must use annotations compatible with your persistence provider and application version. If the entity has already been found but its mapping is invalid, broadening the scan will not fix the model.

### 5.3. Avoid mechanically adding overlapping configurations

If the application already has an explicit repository configuration, adjust the scope and infrastructure references in that configuration. Adding a new `@EnableJpaRepositories` class with overlapping packages can create duplicate registrations.

Explicit configuration can also cause part of the corresponding auto-configuration to back off under Spring Boot's conditions. Therefore, when switching from automatic to explicit configuration, verify that all required repositories remain within the registered scope, not just the repository currently reporting an error.

## 6. Base interfaces, generics, and `@NoRepositoryBean`

An interface used as a base for multiple repositories should not be instantiated as a concrete repository with unresolved generics:

```java
@NoRepositoryBean
interface JpaBaseRepository<T, ID> extends JpaRepository<T, ID> {
}
```

```java
interface CustomerRepository
        extends JpaBaseRepository<Customer, Long> {
}
```

In this example, the base interface does not become a standalone bean; the concrete interface fixes the domain type and ID type so the factory can create the repository.

If `@NoRepositoryBean` is accidentally placed directly on `CustomerRepository`, that interface may be excluded from the candidate set to be created. Conversely, missing the annotation on a generic base interface can cause the framework to attempt processing a type without sufficient metadata.

Do not remove `@NoRepositoryBean` everywhere just to increase the bean count. Determine which interface is a base contract and which actually represents an application repository.

If a repository interface is nested inside another class, also check the module's nested repository detection rules. Some configurations provide an option to support this, but you should not assume every nested interface is scanned like a top-level interface.

## 7. Multiple stores: a shared CRUD API is not enough to choose a factory

When multiple repository modules are present, Spring Data can use strict configuration mode to determine which store a repository belongs to. Signals include module-specific interfaces and domain type annotations.

A declaration relying only on the shared `CrudRepository` may be insufficient if the model or configuration is also ambiguous. A factory may skip an interface it cannot identify as belonging to its store; the downstream consequence is having no bean to inject.

A clearer design can use:

```java
interface JpaCustomerRepository
        extends JpaRepository<JpaCustomerRow, Long> {
}

interface MongoCustomerRepository
        extends MongoRepository<MongoCustomerDocument, String> {
}
```

The JPA model and MongoDB model need their own appropriate mappings. If a class is simultaneously annotated for multiple stores, classification based solely on annotations may no longer be clear.

### Restrict scan and infrastructure per store

```java
@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
    basePackageClasses = JpaCustomerRepository.class,
    entityManagerFactoryRef = "customerEntityManagerFactory",
    transactionManagerRef = "customerJpaTransactionManager"
)
class CustomerJpaConfiguration {
}
```

```java
@Configuration(proxyBeanMethods = false)
@EnableMongoRepositories(
    basePackageClasses = MongoCustomerRepository.class,
    mongoTemplateRef = "customerMongoTemplate"
)
class CustomerMongoConfiguration {
}
```

Repositories must reside in appropriately organized packages, and the referenced infrastructure beans must actually exist. With multiple JPA persistence units, entities must be registered with the right entity manager factory, not merely appear in an arbitrary entity scan.

If you only fix bean creation but point to the wrong database, the configuration is still broken. The final verification step must include read/write operations capable of distinguishing the target store or datasource in a suitable test environment.

`@Primary` and `@Qualifier` help select among existing beans according to their respective roles. They do not automatically select a repository factory for an interface that has not been registered properly.

## 8. Profiles, conditions, and runtime classpath

### 8.1. Configuration exists but is not active

A configuration class can be excluded by a profile or a configuration condition. For example:

```java
@Configuration(proxyBeanMethods = false)
@Profile("customer-persistence")
@EnableJpaRepositories(basePackageClasses = CustomerRepository.class)
class CustomerPersistenceConfiguration {
}
```

If the profile is not enabled, you cannot infer that the repository will be created just because this class exists in the source code. Verify the active profiles and actual properties of the failing process, not just the configuration file the developer is looking at.

Auto-configuration can also be excluded, lack infrastructure conditions, or be disabled via module properties. Property names and meanings must follow the version in use. Do not randomly enable multiple properties without identifying which condition is excluding the configuration.

### 8.2. Source file existence does not mean the class is on the runtime classpath

In a multi-module project, a repository might live in a module not yet added to runtime dependencies, or the class might not appear in the deployed artifact. The IDE seeing the file does not prove the running process can load that type.

Distinguish between:

- Source package and the artifact containing the class.
- Compile-time dependencies versus runtime process dependencies.
- Whether the new artifact has been deployed or the process is still running an old build.
- The application classpath versus the separate test classpath.

If the class is not on the runtime classpath, expanding scan packages will not find it. If the class is present but the configuration is not loaded, fixing dependencies alone will not solve the entire problem.

## 9. Repository is detected but initialization fails

### 9.1. Invalid derived query

For example, the domain has a field `email`, but the repository declares:

```java
Optional<Customer> findByEamil(String email);
```

The factory may have already detected the interface and begun creating queries. A property path error such as `PropertyReferenceException` or an outer query-creation exception is not evidence that the package was not scanned.

The fix is to correct the method name or query expression to match the model, then verify the repository. Do not broaden scanning to fix a typo.

### 9.2. Model or infrastructure not ready

Other cases include:

- The entity does not belong to the persistence unit used by the repository.
- Incorrect generic domain type or ID type.
- Missing entity manager factory, template, mapping context, or fragment dependency.
- Fragment implementation is not detected under the desired configuration.
- Converter or metadata errors causing initialization to fail.
- Connection or store configuration errors during the phase when infrastructure is actually accessed.

Depending on the module and bootstrap mode, some errors only appear when the repository is invoked for the first time. Switching to lazy initialization may defer the error timing, but does not fix the root cause.

### 9.3. Ambiguous or duplicate bean names

Two interfaces in two different packages can generate the same default bean name. Two overlapping scan configurations can also attempt to register the same repository multiple times.

Enabling bean overriding can mask one definition replacing another, causing the application to use an unintended repository. You need to narrow the scan or explicitly set configurations/bean names according to actual needs.

If injecting a common interface implemented by multiple repositories or adapters, select the dependency clearly. Do not guess a qualifier name from a fragment implementation class name instead of identifying the proper repository bean.

## 10. Diagnosing differences between the application and tests

| Environment | Common misconception |
| --- | --- |
| Unit test with Mockito | There is no Spring context to automatically create repositories |
| Web slice test | Repositories are usually outside the loaded scope |
| Repository slice test | Has module support but does not automatically load all external services/configurations |
| Full application test | May see different configurations, profiles, and dependencies than slice tests |
| Packaged application | Runtime classpath and properties may differ from the IDE |

For JPA, a slice test such as `@DataJpaTest` can set up an environment to test repositories, but it still requires appropriate packages, models, and infrastructure. For other modules, use the corresponding module's test support.

If testing a controller where repositories are not loaded, you can provide a mock dependency as required by that test's goal. However, a mock does not prove the real application registered the repository. Do not add mocks to full-application configuration tests to hide wiring errors that need investigation.

Also check whether the test locates the right application configuration class. A test configuration class or separate profile can make the context differ from the failing process.

## 11. Observe evidence instead of trial-and-error annotation changes

### 11.1. Narrow logging to repository configuration

You can enable appropriate logging for Spring Data's repository configuration package, for example:

```yaml
logging:
  level:
    org.springframework.data.repository.config: DEBUG
```

Logs are useful when they show which module is scanning, which scope is being processed, and which candidates were not recognized. Exact message text depends on the version and module; do not rely on memorizing verbatim messages for diagnosis.

In Spring Boot, the auto-configuration conditions report can help explain which configurations were applied or backed off. It complements repository scan logs, rather than replacing reading the exception of a bean that failed to initialize.

There is no need to enable full query logging if the repository has not even been registered. Starting at the configuration layer avoids noise and unnecessary log volume.

### 11.2. Distinguish bean definition from a working bean

A context check can verify the number of beans by type:

```java
@SpringBootTest
class CustomerRepositoryWiringTest {

    @Autowired
    ApplicationContext context;

    @Test
    void createsExactlyOneCustomerRepository() {
        assertThat(context.getBeansOfType(CustomerRepository.class))
            .hasSize(1);
    }
}
```

This example uses JUnit Jupiter and AssertJ, omitting imports and infrastructure configuration. If the context fails before the test runs, inspect the startup cause; an unexecuted assertion is not a flaky test error.

Looking up the bean can trigger deferred initialization. After verifying wiring, write a test that invokes a representative method against a test store to confirm the required execution path. A bean count assertion does not replace mapping or query tests.

### 11.3. Inspect the right context

An application may have multiple application contexts or parent/child contexts. A bean registered in one context does not automatically mean every location sees it the same way.

If log evidence says the repository was created while the injection point still reports it missing, compare the context, injection type, generic types, and qualifiers. Do not compare only the simple interface name in the log.

## 12. Ordered troubleshooting workflow

### Step 1: Record the exact symptom

Identify the repository type to inject, which bean depends on it, which context fails, and when it fails: at startup, on first call, or only in tests.

### Step 2: Read the cause chain

Distinguish missing beans, multiple beans, and failed bean creation. If the cause is a query or mapping error, fix that layer before changing scans.

### Step 3: Verify the class and configuration are actually present

Check the runtime classpath, loaded configuration classes, profiles, conditions, and any related excluded auto-configurations.

### Step 4: Cross-check the three scopes

```text
Component/configuration scan
Repository scan
Domain mapping or store entity scan
```

Pinpoint which configuration is responsible for each scope and where the actual packages live.

### Step 5: Verify the factory and infrastructure

Check module-specific interfaces, domain annotations, and referenced entity manager factories or templates. With multiple stores or datasources, use test data that can distinguish the target destination.

### Step 6: Apply the smallest fix that resolves the cause

For example, import an unloaded configuration class, change a marker package, add an entity to the right persistence unit, or fix a query method. Avoid broadening all scans and enabling bean overriding simultaneously, as it becomes hard to know which change was actually needed.

### Step 7: Re-verify at two levels

Verify that the right repository bean exists, then verify a representative data operation. Also check that other repositories were not lost after replacing auto-configuration with explicit configuration.

## 13. Practical scenario: moving a repository to a shared module

Initially, `CustomerRepository` lived under the main application's package. After extracting a module, the repository moved to `com.example.customer.repository` and the entity moved to `com.example.customer.domain`.

The service began reporting a missing bean. One developer added `@Repository` to the interface; another broadened component scan, only to encounter an unmanaged entity error afterward.

A sound analysis is:

1. Verify the new module is on the runtime classpath.
2. Verify the repository configuration scans the new package, rather than only opening component scan.
3. Include the entity in the mapping of the right entity manager factory.
4. Preserve the scope of other repositories in use, avoiding unintended narrowing when configuring explicitly.
5. Verify bean creation and a representative query in a test environment.

Here, two consecutive errors may exist: initially the interface was not detected, and afterward the model was unmanaged. The error changing after a fix does not necessarily prove the fix was wrong; determine which new stage has been reached.

## 14. Practice exercise

An application has both JPA and MongoDB. A repository uses `CrudRepository<Customer, Long>`, the domain class carries annotations from both stores, the configuration class is outside component scan, and the current test is a web slice. In production, the service reports a missing repository; when broad scanning is added, the application reports duplicate beans.

Propose a diagnosis:

1. Which symptoms belong to the test context and which belong to the application configuration?
2. Which configuration classes need to be loaded, and which packages should each factory scan?
3. How should the models and interfaces be clearly separated by store?
4. Why are `@Repository`, `@Primary`, or enabling bean overriding insufficient to solve the entire problem?
5. What evidence is needed to confirm the repository points to the right store after successful initialization?

A good solution should pinpoint the cause at each stage, rather than lumping every error into "Spring cannot scan."

## 15. Key takeaways

A repository bean can be missing due to the classpath, inactive configuration, scan scope, store identification, or dependency selection. Even a detected repository can still fail during query creation, mapping, or infrastructure setup.

Effective diagnosis starts by classifying the exception, separating component scan from repository scan and domain mapping, and then verifying the actual factory and resources. Spring Data's shared abstractions help organize APIs; bean creation and execution behavior must still be verified against the specific module and datastore in use.
