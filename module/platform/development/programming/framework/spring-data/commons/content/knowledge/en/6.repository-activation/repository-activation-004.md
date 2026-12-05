# `basePackages`, `basePackageClasses`, and Scan Filters

Declaring an interface that extends `CrudRepository` is not enough for that interface to become a bean capable of accessing data. The repository infrastructure must be activated, find the interface within the scan scope, recognize that it belongs to the appropriate module, and create a proxy along with the required store components.

This lesson belongs to the **Repository Activation** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`). We focus on three scoping tools: `basePackages`, `basePackageClasses`, and the `includeFilters`/`excludeFilters` filters. The goal is to know **which repositories are considered for registration**, without confusing scanning with entity mapping, database selection, or the store's query execution capabilities.

The main examples use `@EnableJpaRepositories` from Spring Data JPA. Many Spring Data modules offer similar configuration mechanisms, but the activation annotation and supported attributes must be verified for the specific module and version in use. Commons does not provide a single generic annotation that automatically enables every repository type for every data store.

## 1. Where Does Repository Scanning Sit in the Initialization Path?

You can view the registration process through the following responsibilities:

```mermaid
flowchart TD
    CONFIG[Activation configuration is loaded] --> BASE[Determine base packages]
    BASE --> FILTER[Evaluate filters and candidate conditions]
    FILTER --> STORE[Detect repository for the matching module]
    STORE --> BEAN[Register infrastructure and create repository proxy]
    BEAN --> QUERY[Prepare methods and queries per module]
```

This is a functional map, not a guarantee about when every internal object is initialized. For instance, bootstrap mode can affect when a repository is instantiated or validated.

Keep three questions separate:

| Question | Related tool or configuration |
| --- | --- |
| Which repository interfaces are found and evaluated? | Base packages, filters, repository candidate conditions. |
| Which domain types are managed by persistence? | Mapping, entity scanning, or the module's mapping context. |
| Which connection and transaction manager does the repository use? | Corresponding store, factory, datasource, or client configuration. |

An interface residing inside a scanned package may still not become a bean because it is excluded, is not a valid repository, is annotated with `@NoRepositoryBean`, or is not claimed by a module. Conversely, a mapped entity does not mean its repository is automatically scanned in every location.

## 2. Starting from the Default Scope

JPA configuration example:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories
public class JpaRepositoryConfig {
}
```

When no base packages are declared, the JPA activation mechanism uses the configuration class's package as the starting point by convention. In this example, that is `com.example.shop.config` and its matching subpackages, not the entire `com.example.shop` by default.

If the repository lives in `com.example.shop.persistence.jpa`, it is in a different branch from `config`. The configuration above may fail to find the repository the author expects.

A common mistake is moving a configuration class to another package during refactoring and forgetting that the default scope changes too. Merely having `@Configuration` does not preserve the old scan scope.

### 2.1. The Configuration Must Actually Be Loaded

An `@EnableJpaRepositories` annotation on a class that is neither imported nor within configuration discovery scope will not take effect on its own.

You can bring the configuration class into the context via an explicit path, such as:

```java
@Import(JpaRepositoryConfig.class)
```

or let the application's component/configuration scanning find it. When diagnosing a missing repository, check that the activation configuration was loaded before editing packages or filters.

## 3. `basePackages`: Selecting Packages by Name

### 3.1. One or Multiple Base Packages

```java
package com.example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
    basePackages = "com.example.shop.persistence.jpa"
)
public class JpaRepositoryConfig {
}
```

The scope begins at the declared package and includes subpackages according to the scanning mechanism. The names here are Java package names, not operating-system directory paths.

Multiple roots example:

```java
@EnableJpaRepositories(basePackages = {
    "com.example.shop.orders.persistence.jpa",
    "com.example.shop.catalog.persistence.jpa"
})
```

The roots describe the set of scopes to examine. Do not misunderstand two roots as an intersection condition requiring an interface to sit in both packages simultaneously.

### 3.2. Advantages and Risks

`basePackages` is easy to read and useful when configuring specific packages. However, a misspelled string is still valid Java:

```java
@EnableJpaRepositories(basePackages = "com.example.shop.persistnce.jpa")
```

The compiler is not required to verify that the package in that string exists. Depending on the overall context and usage points, the application may start with missing beans or fail when injecting dependencies.

When renaming packages, do not assume refactoring tools always update every configuration string. Re-verify the scope and registration results.

### 3.3. Avoid Choosing an Overly Broad Root

```java
@EnableJpaRepositories(basePackages = "com.example")
```

A broad root can pull repositories belonging to experimental modules, other stores, or persistence regions with different configurations into consideration. Having filters does not make an overly broad scope a clearer choice than a proper boundary.

Choose roots aligned with your repository organization boundaries, and use filters for intentional distinctions within those boundaries.

## 4. `basePackageClasses`: Selecting a Package via a Java Type

### 4.1. Creating a Marker Class in the Right Location

```java
package com.example.shop.persistence.jpa;

public final class JpaRepositoryPackage {
    private JpaRepositoryPackage() {
    }
}
```

This class does not need to be an entity, repository, or Spring bean. It simply provides a package location that can be referenced as a Java type.

Corresponding configuration:

```java
package com.example.shop.config;

import com.example.shop.persistence.jpa.JpaRepositoryPackage;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(basePackageClasses = JpaRepositoryPackage.class)
public class JpaRepositoryConfig {
}
```

The framework takes the **marker's package**, rather than scanning only the marker class itself. With the placement above, scanning starts at `com.example.shop.persistence.jpa` and continues down into subpackages.

### 4.2. Placing the Marker in a Subpackage Can Narrow the Scope

If the marker is moved to:

```text
com.example.shop.persistence.jpa.marker.JpaRepositoryPackage
```

then the marker's base package becomes `com.example.shop.persistence.jpa.marker`. Repositories directly inside `com.example.shop.persistence.jpa` do not automatically count as subpackages of it.

Having `Package` in the class name does not determine scope; the `package` declaration location does. If a real repository interface is used as the marker, that interface's package is used under the same rule.

### 4.3. Type Safety Does Not Mean Immutable Scope

A `.class` reference lets the compiler verify the type exists and usually integrates well with refactoring tools. However, if you move the marker to another package, the scan scope also shifts by design.

Do not add entity or stereotype annotations to the marker just to “trigger scanning.” Those annotations are unnecessary for identifying a package and can introduce unintended semantics.

### 4.4. Multiple Markers for Multiple Roots

```java
@EnableJpaRepositories(basePackageClasses = {
    OrdersJpaPackage.class,
    CatalogJpaPackage.class
})
```

Each marker represents its own package. Place markers at the boundaries the project wants to expose to configuration.

Prefer one primary way to express scope within a configuration: either package names or markers. Do not treat declaring both `basePackages` and `basePackageClasses` as a way to ask for a scope intersection; if you do combine them, understand how the module's annotation aggregates the provided roots.

## 5. What Do Filters Select Within the Scope?

Base packages answer “where to search.” Filters answer “which candidates match conditions inside the searched area.” An include filter does not pull in repositories sitting outside all base packages.

Configuration typically uses these attributes:

```java
includeFilters = ...
excludeFilters = ...
```

Filter entries can be declared using `@ComponentScan.Filter`. Reusing this annotation type does not mean repositories are registered by regular component scanning; the repository infrastructure remains responsible for creating proxies.

### 5.1. Semantics of Include and Exclude

In the standard repository scanning mechanism, when explicit include filters are declared, those filters define the match set instead of the default include criteria. The infrastructure still validates repository candidates. Therefore, do not interpret `includeFilters` as “add a few extra types while still always keeping all default repositories.”

With typical filter configuration:

- Multiple include filters create multiple ways to match; a candidate can be accepted when it matches an applicable include filter.
- Exclude filters remove matching candidates from the result, even if they matched an include filter.
- Matching an include filter is not enough if the type fails repository conditions or is not handled by the module.

You can use the following decision model when reading a configuration:

```text
Inside a base package?
    No -> not considered by this scan pass.
    Yes -> check matching include conditions.
        No match -> not selected.
        Match -> excluded or invalid under repository infrastructure?
            Yes -> not registered from this candidate.
            No -> continue module detection/registration flow.
```

This is a logical interpretation of conditions, not a mandatory internal execution order of every framework code path.

### 5.2. Filters Do Not Turn Regular Classes into Repositories

A `ReportFormatter` class matching a regex or marker annotation does not become a Spring Data repository. The infrastructure requires a valid repository definition, such as an interface extending `Repository` appropriately or an interface using the supported `@RepositoryDefinition` mechanism.

Filters do not replace domain type declarations, ID types, repository factories, or store components.

## 6. Complete Scoping Example: Marker, Include, and Exclude

Suppose types are organized as follows:

```text
com.example.shop
├── config
│   └── JpaRepositoryConfig
├── model.jpa
│   └── BookEntity
└── persistence.jpa
    ├── JpaRepositoryPackage
    ├── ExposedRepository
    ├── BookRepository
    ├── InternalBookRepository
    └── experimental
        └── ExperimentalBookRepository
```

Each public type below belongs to its own Java file named after the class or interface. This is a sample layout for explaining configuration, not a request to create extra files in the current documentation.

### 6.1. Annotation Marking Exposed Repositories

```java
package com.example.shop.persistence.jpa;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface ExposedRepository {
}
```

The annotation does not need to be meta-annotated with `@Repository`. In the sample, attach the marker directly to each interface to be selected, rather than assuming an annotation on a parent interface is automatically inherited as a filter condition in every case.

### 6.2. Minimal JPA Model

```java
package com.example.shop.model.jpa;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class BookEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String title;

    protected BookEntity() {
    }

    public BookEntity(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

This mapping belongs to JPA. It is not governed by repository include/exclude filters.

### 6.3. Three Repositories Sharing One Domain Type

```java
package com.example.shop.persistence.jpa;

import com.example.shop.model.jpa.BookEntity;
import org.springframework.data.repository.CrudRepository;

@ExposedRepository
public interface BookRepository extends CrudRepository<BookEntity, Long> {
}
```

```java
package com.example.shop.persistence.jpa;

import com.example.shop.model.jpa.BookEntity;
import org.springframework.data.repository.CrudRepository;

public interface InternalBookRepository extends CrudRepository<BookEntity, Long> {
}
```

```java
package com.example.shop.persistence.jpa.experimental;

import com.example.shop.model.jpa.BookEntity;
import com.example.shop.persistence.jpa.ExposedRepository;
import org.springframework.data.repository.CrudRepository;

@ExposedRepository
public interface ExperimentalBookRepository
        extends CrudRepository<BookEntity, Long> {
}
```

Reusing one entity here keeps the focus on scan conditions rather than selecting different domain types. In a real application, organize repositories by business needs and boundaries rather than duplicating interfaces merely to produce multiple beans with identical functions.

### 6.4. Configuration Selecting the Annotation While Excluding the Experimental Branch

```java
package com.example.shop.config;

import com.example.shop.persistence.jpa.ExposedRepository;
import com.example.shop.persistence.jpa.JpaRepositoryPackage;
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.FilterType;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
    basePackageClasses = JpaRepositoryPackage.class,
    includeFilters = @ComponentScan.Filter(
        type = FilterType.ANNOTATION,
        classes = ExposedRepository.class
    ),
    excludeFilters = @ComponentScan.Filter(
        type = FilterType.REGEX,
        pattern = "com\\.example\\.shop\\.persistence\\.jpa\\.experimental\\..*"
    )
)
public class JpaRepositoryConfig {
}
```

Expectations from this configuration alone:

| Interface | In root? | Matches include? | Matches exclude? | Selected? |
| --- | --- | --- | --- | --- |
| `BookRepository` | Yes | Yes | No | Yes, if other JPA conditions are valid. |
| `InternalBookRepository` | Yes | No | No | No. |
| `ExperimentalBookRepository` | Yes | Yes | Yes | No. |
| Repository in `com.example.other` | No | Not evaluated | Not evaluated | No. |

`ExperimentalBookRepository` is still excluded despite carrying the marker. This is why you should check both include and exclude filters when an interface looks eligible yet has no bean.

Regex matches against the fully qualified type name. In Java string literals, regex dots must be escaped with double backslashes as shown; that is Java's string-escaping layer before the regex is interpreted.

## 7. Choosing the Right Filter Type

Commonly used types:

| `FilterType` | Criterion | Appropriate use case |
| --- | --- | --- |
| `ANNOTATION` | Types carrying the specified annotation per annotation filtering rules. | Intentionally marking a group of repositories. |
| `ASSIGNABLE_TYPE` | Types assignable to the specified type. | Grouping repositories by a shared interface or root type. |
| `REGEX` | Type names matching a regular expression. | A stable naming convention or package branch. |
| `CUSTOM` | Rule implemented by a `TypeFilter`. | Need to inspect metadata under conditions built-in filters cannot express cleanly. |

The snippets below are alternative options explaining filter types, not mandatory filters to add all at once to a main configuration.

### 7.1. `ASSIGNABLE_TYPE` Checks Type Assignability

Suppose there is a marker interface that does not extend `Repository`:

```java
public interface PublicRepositoryTag {
}
```

A concrete repository can extend both the data contract and the marker:

```java
public interface PublicBookRepository
        extends CrudRepository<BookEntity, Long>, PublicRepositoryTag {
}
```

Corresponding filter:

```java
includeFilters = @ComponentScan.Filter(
    type = FilterType.ASSIGNABLE_TYPE,
    classes = PublicRepositoryTag.class
)
```

Do not interpret this filter type as “only the exact interface named as the marker.” It checks assignability, so matching subtypes match as well.

Similarly, excluding by a base repository can also exclude every concrete repository extending that base. When the goal is simply not to create a bean for the base interface, use `@NoRepositoryBean` for its intended role rather than an overly broad exclude filter.

### 7.2. `REGEX` Differs from Path Globs

A type-name regex is not a filesystem path like `src/main/java/...` and does not use filesystem wildcard syntax by default.

In regex:

- An unescaped dot matches any character per regex rules, not only package dots.
- `.*` represents a sequence of characters; a single `*` is not the way to write “all repositories.”
- Java string literals apply their own escaping layer before the regex engine.

Test your pattern against the exact fully qualified names the configuration intends to accept and reject. An overly broad pattern can drop more beans than expected.

### 7.3. `CUSTOM` When Annotation Values Need to Be Read

`ANNOTATION` works well for selecting types with a marker. If you need to select based on an annotation attribute value, a custom filter can be used when genuinely necessary.

Example annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface RepositoryGroup {
    String value();
}
```

A filter reading metadata directly:

```java
import java.io.IOException;
import java.util.Map;
import org.springframework.core.type.classreading.MetadataReader;
import org.springframework.core.type.classreading.MetadataReaderFactory;
import org.springframework.core.type.filter.TypeFilter;

public final class PublicGroupFilter implements TypeFilter {

    @Override
    public boolean match(
            MetadataReader metadataReader,
            MetadataReaderFactory metadataReaderFactory) throws IOException {
        Map<String, Object> attributes = metadataReader
            .getAnnotationMetadata()
            .getAnnotationAttributes(RepositoryGroup.class.getName());
        return attributes != null
            && "public".equals(attributes.get("value"));
    }
}
```

Configuration:

```java
includeFilters = @ComponentScan.Filter(
    type = FilterType.CUSTOM,
    classes = PublicGroupFilter.class
)
```

In this example, the interface must carry `@RepositoryGroup("public")` directly per the written filter rule. If composed annotations or inheritance relationships need to be considered, that behavior must be explicitly designed and tested.

Filters serve metadata selection during initialization. Do not query databases, call remote services, or depend on current user state inside a filter. Use built-in filter types when they express the condition well enough; custom filters increase the maintenance responsibility of scanning rules.

## 8. `@NoRepositoryBean` Is Not a Package Filter

A base interface can provide a shared contract without specifying a concrete domain type yet:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseRepository<T, ID> extends CrudRepository<T, ID> {
}
```

Concrete repositories can extend it and supply domain and ID types:

```java
public interface ConcreteBookRepository
        extends BaseRepository<BookEntity, Long> {
}
```

`@NoRepositoryBean` indicates that the base interface is not a repository that needs its own bean created. It is not meant to exclude an entire package or prevent child interfaces from becoming repositories.

Concrete repositories must still satisfy package, filter, and module conditions. If the configuration includes by annotation, extending the base does not automatically substitute for the marker required by the include filter.

A common mistake is excluding by `ASSIGNABLE_TYPE` of `BaseRepository`. That can match all child repositories and exclude the very beans the application wants created.

## 9. Do Not Confuse with Component Scan and Entity Scan

All three configurations may mention packages, yet produce different results:

| Configuration | Primary target in the JPA example |
| --- | --- |
| Component/configuration scanning | Finding services, configurations, and components per Spring rules. |
| `@EnableJpaRepositories` | Finding and registering repositories via Spring Data JPA. |
| Entity scanning or persistence unit config | Identifying entities managed by the JPA provider. |

### 9.1. Expanding Component Scan Does Not Necessarily Expand Repository Scan

In Boot, auto-configuration packages are used by their own mechanism to determine persistence-related default scopes. Do not assume that changing `scanBasePackages` on `@SpringBootApplication` automatically reconfigures all entity and repository packages in the same way.

If entities or repositories are placed outside the default region, explicitly configure the corresponding mechanism. For example, with appropriate JPA/Boot setup, use entity scanning for entities and `@EnableJpaRepositories` for repositories.

Placing `@Repository` on an interface also does not replace activating the repository factory. Regular component scanning does not automatically implement all methods of a data interface.

### 9.2. Repository Scanned, Yet Entity Still Unmanaged

For example, the repository lies in the right package, but `BookEntity` does not yet belong to the persistence unit used by that repository. The context may fail with an unmanaged-type error.

Fix this case in the entity mappings or entity scope of the right persistence unit, not by randomly widening repository packages.

### 9.3. Filters Do Not Enable Query Features or Auditing

Selecting a repository does not mean the module supports every return type or keyword the interface uses. Derived queries, `Page`, projections, and Query by Example must still be validly executable by the module.

Similarly, an include filter on repositories does not register an auditor provider or enable auditing. Those beans and infrastructure pieces have their own configuration mechanisms.

## 10. When an Application Has Multiple Stores or Multiple JPA Configurations

### 10.1. Separating Module Repository Scopes

Organizational example:

```text
com.example.shop.persistence.jpa
com.example.shop.persistence.mongo
```

A JPA configuration has its marker in the JPA branch. A MongoDB configuration, when the project has the corresponding MongoDB module and connection, can start like this:

```java
@Configuration(proxyBeanMethods = false)
@EnableMongoRepositories(basePackageClasses = MongoRepositoryPackage.class)
public class MongoRepositoryConfig {
}
```

`MongoRepositoryPackage` must reside in the MongoDB repository branch to be scanned. This snippet is an option for adding a store, not part of the minimal JPA/H2 configuration in the test example below.

When multiple Spring Data modules are present simultaneously, the infrastructure may use stricter detection modes to identify which module owns a repository, relying on signals such as store-specific interfaces or supported domain annotations. Clear packages narrow candidates; they do not let JPA process a model that is only valid for MongoDB.

Avoid letting two configurations broadly scan the same group of repositories and hoping registration order picks the right one. If a domain type carries annotations from multiple stores, understand the module-detection consequences and design scopes intentionally.

### 10.2. Two JPA Persistence Units Require More Than Packages

Suppose there is an orders database and a reporting database. Beyond separate packages, a configuration may need to specify the factory and transaction manager:

```java
@EnableJpaRepositories(
    basePackageClasses = OrdersJpaPackage.class,
    entityManagerFactoryRef = "ordersEntityManagerFactory",
    transactionManagerRef = "ordersTransactionManager"
)
```

The referenced beans must actually be configured with the corresponding datasource, entities, and persistence unit. Declaring names in the annotation does not create them.

`basePackages` is not a connection router. If the package is right yet the repository is bound to the wrong factory, it can still hit the wrong persistence unit or fail to find managed entities.

### 10.3. Watch Out for Overlapping Scan Scopes

If two configurations evaluate the same interface, you may run into duplicate registration, bean name conflicts, or behavior dependent on specific registration mechanisms. Do not treat enabling bean overriding as the default fix; first clarify ownership of each repository region.

Boot auto-configuration can back off when it detects matching explicit repository configuration, depending on the conditions of the version in use. Therefore, do not conclude that every combination of Boot with `@EnableJpaRepositories` causes duplicate scanning either. Observe which configurations actually take effect rather than guessing solely from how many annotations are visible.

## 11. Verifying the Set of Actually Registered Repositories

A test that only verifies the context boots is insufficient for cases where “some repositories must exist and some must not.” Verify both sides of the condition directly.

The example below tests the JPA configuration from section 6. The entity scanning imports in the test use the Spring Boot 3.x layout with Jakarta Persistence; if using a different major version, check that version's modules and annotation packages.

Prerequisites to run the example:

- The JPA starter, Boot test library, and H2 on the test classpath with compatible versions.
- The `BookEntity`, marker, annotation, three repositories, and JPA configuration shown earlier.
- No external database URL or environment override pointing the test at data that should be preserved.

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.config.JpaRepositoryConfig;
import com.example.shop.model.jpa.BookEntity;
import com.example.shop.persistence.jpa.BookRepository;
import com.example.shop.persistence.jpa.InternalBookRepository;
import com.example.shop.persistence.jpa.experimental.ExperimentalBookRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;

@SpringBootTest(
    classes = RepositoryScopeTest.TestApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE,
    properties = {
        "spring.data.jpa.repositories.enabled=false",
        "spring.datasource.generate-unique-name=true",
        "spring.jpa.hibernate.ddl-auto=create-drop"
    }
)
class RepositoryScopeTest {

    @Autowired
    private ApplicationContext context;

    @Test
    void registersOnlyRepositoriesSelectedByTheConfiguration() {
        assertThat(context.getBeansOfType(BookRepository.class))
            .hasSize(1);
        assertThat(context.getBeansOfType(InternalBookRepository.class))
            .isEmpty();
        assertThat(context.getBeansOfType(ExperimentalBookRepository.class))
            .isEmpty();
    }

    @Configuration(proxyBeanMethods = false)
    @EnableAutoConfiguration
    @EntityScan(basePackageClasses = BookEntity.class)
    @Import(JpaRepositoryConfig.class)
    static class TestApplication {
    }
}
```

### 11.1. Why Does the Test Import a Specific Configuration?

The test intentionally loads `JpaRepositoryConfig` instead of component-scanning all application configurations. This isolates which configuration produces the result and prevents another scan pass from accidentally creating beans for interfaces meant to be excluded in the example.

The property `spring.data.jpa.repositories.enabled=false` here turns off Boot's JPA repository auto-configuration within the test scope; it does not disable the `@EnableJpaRepositories` annotation that the test explicitly imported. The goal is to test that specific configuration in isolation. This is not a mandatory property to add to every application using repositories.

The test still uses the required auto-configuration for JPA and datasource, along with explicit entity scanning. If mappings or a test database are missing, the context may fail before assertions run; such errors must be fixed in their corresponding layer.

### 11.2. Checking by Bean Type or Bean Name?

The test uses repository types to verify the contracts required for injection. If the application also has bean-name or qualifier requirements, verify those requirements separately.

Two interfaces sharing the same simple name in two different packages can cause bean-naming issues even when both scopes are selected properly. Filters resolve the candidate set; they do not automatically design a naming convention suitable for every case.

### 11.3. How Far Does This Test Prove Correctness?

Within the tested context and configuration, it confirms:

- The allowed repository has exactly one bean of the selected type.
- The repository missing the marker has no bean.
- The repository matching include yet sitting in the excluded branch has no bean.

It does not test all query methods, CRUD data, or connections to deployment databases. When adding queries, projections, or auditing, add tests for those respective capabilities instead of treating a scope test as covering all of persistence.

To verify overall wiring of the real application, you may need another test using the real application configuration. Isolated scan-configuration tests and full-application integration tests answer two complementary questions.

## 12. Diagnosing Incorrect Scan Results

| Symptom | What to check |
| --- | --- |
| No repository beans at all | Was activation configuration loaded, is the module on the classpath, are root packages correct? |
| One specific repository is missing | Is it under the marker package, does it match include, is it excluded? |
| Repository missing marker still appears | Is another scan configuration or auto-configuration path creating it? |
| Experimental branch still gets a bean | Does the regex match the fully qualified name, is the class in the expected package, is another scan running? |
| Base repository gets a bean | Is `@NoRepositoryBean` missing or the base definition inappropriate? |
| All child repositories vanish together | Is an `ASSIGNABLE_TYPE` exclude removing the whole type hierarchy? |
| Domain type is unmanaged | Entity scan, mappings, and the factory/persistence unit used by the repository. |
| Bean conflict when adding a store | Overlapping packages, module detection, naming conventions, or duplicate registration configs. |
| Nested repository is not seen | Does the module require a separate option for nested repositories? Widening packages alone will not resolve this condition. |
| Error appears only on first invocation | Is bootstrap/initialization mode deferring repository construction or validation? |

Module logs often report the repository discovery process or the number detected. Use that as a supporting signal and then verify the expected beans; do not look solely at a total count to conclude every interface belongs to the right configuration.

A useful investigation sequence:

1. Identify the exact context and active profiles starting up.
2. Confirm the activation configuration class is in effect.
3. Compute base packages from the literal strings or actual marker locations.
4. Take the fully qualified interface name and check it against each filter condition.
5. Check repository conditions, `@NoRepositoryBean`, and module detection.
6. Inspect mappings, factories, and store components once scope is clear.

Change one well-reasoned group of conditions and observe again. Widening scanning to the highest root package may make missing-bean errors disappear immediately while quietly pulling in unintended repositories.

## 13. Applied Exercises

### Exercise 1: Marker in the Wrong Branch

The marker sits in `com.example.billing.jpa.marker`, while repositories sit in `com.example.billing.jpa.invoice`. `basePackageClasses` references the marker. Why might the repositories not be found?

**Hint:** The marker's package is the scan root; `invoice` is a sibling branch of `marker`, not a subpackage of it. Place the marker at the boundary you want to scan or pick another appropriate root.

### Exercise 2: Both Include and Exclude Match

A repository has the included marker, yet also matches an exclude regex. Will it be registered from this scan pass?

**Hint:** No. Exclude filters reject candidates even if an include condition matched. If a bean still appears, look for another registration source.

### Exercise 3: Excluding the Base Loses Child Repositories Too

A configuration uses an `ASSIGNABLE_TYPE` exclude for `BaseRepository`. Afterward, all concrete repositories extending the base disappear.

**Hint:** The filter matches assignability, not solely the exact base interface. Use `@NoRepositoryBean` for the base-interface role and keep selection conditions for concrete repositories clear.

### Exercise 4: Changing Component Scan Still Leaves Repositories Missing

An application widens `scanBasePackages` to find services in another module. That module's repositories still have no beans.

**Hint:** Component scan and repository scan are not the same configuration. Identify the default auto-configuration package or explicitly configure module-specific repository activation.

### Exercise 5: Same JPA, Two Databases

Two repository branches were separated into distinct packages, yet one branch still uses the wrong persistence unit.

**Hint:** Check `entityManagerFactoryRef`, `transactionManagerRef`, entities, and datasources configured for each factory. Packages only select interfaces; they do not select connections.

A well-defined scan scope must express three things: **which packages are examined, which conditions select or exclude repositories, and which store configuration is responsible for the selected beans**. `basePackages` and `basePackageClasses` define the search region; filters refine candidates; mappings and store infrastructure complete the repository's ability to function.
