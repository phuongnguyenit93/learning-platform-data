# Store-Module @Enable...Repositories Annotations

A repository interface does not automatically become a bean simply because it exists in the source code. Spring needs a mechanism to detect the interface, identify the responsible module, register a bean definition, and create an appropriate implementation or proxy.

Spring Data Commons provides the shared infrastructure for this process. Repository activation, however, belongs to the store integration module, using annotations such as `@EnableJpaRepositories`, `@EnableMongoRepositories`, or `@EnableR2dbcRepositories`. Each annotation connects repository scanning with the repository factory and data infrastructure of its corresponding technology.

This lesson belongs to the **Repository Activation** chapter and focuses on four questions: is the configuration loaded, which packages are scanned, which module manages the repository, and which data resources does the repository use.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the role of the `@Enable...Repositories` annotation family.
- Choose the appropriate annotation by store and by imperative or reactive model.
- Configure scanning scope using `basePackages` or `basePackageClasses`.
- Distinguish repository scanning from component scanning and persistence type detection.
- Bind repositories to the right infrastructure beans when multiple data sources exist.
- Coordinate explicit configuration with Spring Boot auto-configuration.
- Diagnose missing beans, duplicate beans, or repository creation failures.

## 2. From Interface to Repository Bean

Consider a JPA declaration:

```java
package example.customer.jpa;

import org.springframework.data.jpa.repository.JpaRepository;

public interface JpaCustomerRepository
        extends JpaRepository<CustomerEntity, Long> {
}
```

`CustomerEntity` is an appropriately mapped JPA entity. The interface defines the operation contract and domain type, but does not by itself provide an object for Spring to inject into a service.

A general activation flow looks like this:

```text
Load configuration class
    -> process the module's activation annotation
    -> determine scanning scope and conditions
    -> detect matching repository interfaces
    -> register bean definitions via module infrastructure
    -> create repository factory with data resources
    -> create proxy and execution components
    -> provide bean to injection points
```

The components behind the proxy may handle standard CRUD methods, derived queries, declared queries, fragments, or custom implementations. Not every method executes through the exact same path.

When parts of the infrastructure are created and validated can depend on bootstrap configuration or lazy initialization. Therefore, a context starting up successfully does not always prove that every query and connection has already been exercised successfully.

## 3. A Module's Annotation Activates That Module's Repositories

| Requirement | Commonly used annotation | Responsible module |
| --- | --- | --- |
| JPA repository | `@EnableJpaRepositories` | Spring Data JPA |
| Imperative MongoDB repository | `@EnableMongoRepositories` | Spring Data MongoDB |
| Reactive MongoDB repository | `@EnableReactiveMongoRepositories` | Reactive side of Spring Data MongoDB |
| JDBC repository | `@EnableJdbcRepositories` | Spring Data JDBC |
| R2DBC repository | `@EnableR2dbcRepositories` | Spring Data R2DBC |

Similar-looking names do not mean these annotations are aliases. A JPA repository requires JPA infrastructure; a MongoDB annotation will not create a JPA implementation just because the interface extends a Commons abstraction.

Some common packages:

```text
org.springframework.data.jpa.repository.config.EnableJpaRepositories
org.springframework.data.mongodb.repository.config.EnableMongoRepositories
org.springframework.data.mongodb.repository.config.EnableReactiveMongoRepositories
org.springframework.data.jdbc.repository.config.EnableJdbcRepositories
org.springframework.data.r2dbc.repository.config.EnableR2dbcRepositories
```

There is no single generic Commons annotation that can automatically connect every repository to every store without the corresponding module and configuration.

Even among annotations sharing the same prefix, the list of attributes may differ. Do not copy a JPA configuration attribute to MongoDB just because the annotation names follow a similar pattern. Check the actual module API and version line.

## 4. Prerequisites Before Enabling Repository Scanning

Three groups of prerequisites should be distinguished:

| Category | Question to answer |
| --- | --- |
| Dependencies | Are the store module and compatible libraries on the classpath? |
| Loaded configuration | Does the class carrying the annotation actually participate in the application context? |
| Data infrastructure | Are the required bean factory, template, entity manager, or connection configured? |

### 4.1. Dependencies Must Match the Repository

To use `@EnableJpaRepositories`, the project must include Spring Data JPA along with its required infrastructure. Adding only `spring-data-commons` does not provide JPA's annotation or repository factory.

For reactive repositories, you must also choose a module and driver suited to the reactive model. Placing a reactive return-type library next to a synchronous repository does not turn the data access infrastructure non-blocking.

### 4.2. Having `@Configuration` in Code Does Not Guarantee It Is Loaded

A configuration class only takes effect when the context knows about it—for example, found via component scanning, imported via `@Import`, or registered explicitly when creating the context.

For instance, if the configuration lies outside the application's scan scope and is not imported, the activation annotation on it will not be processed.

Do not start fixing queries or mappings before confirming that the activation configuration has actually been loaded.

### 4.3. Activation Annotations Do Not Replace Connection Configuration

Enabling repository scanning does not automatically resolve every URL, credential, driver, schema, or database. Some Boot applications receive related components through auto-configuration, but that is an additional configuration mechanism with its own conditions.

In a manually configured context, the application must provide the required data infrastructure. A properly detected repository can still fail during bean creation due to missing underlying resources.

## 5. Configuring Package Scan Scope

### 5.1. `basePackages`: Specifying by Package Name

JPA configuration example:

```java
package example.configuration;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(basePackages = "example.customer.jpa")
public class CustomerJpaRepositoriesConfiguration {
}
```

The scope generally includes the specified package and its subpackages according to the scanning mechanism. Avoid setting an overly broad scope if repositories belonging to multiple stores or multiple data sources live underneath.

Package strings are easy to read, though package renames may not update every string reference the way IDEs update type references.

### 5.2. `basePackageClasses`: Using a Representative Type

Another option:

```java
package example.configuration;

import example.customer.jpa.JpaCustomerRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
        basePackageClasses = JpaCustomerRepository.class)
public class CustomerJpaRepositoriesConfiguration {
}
```

The passed type represents the package to scan. This attribute does not mean “create only the bean for the class listed here”; other matching candidates within the package scope can still be detected.

You can place an empty marker type in the repository package to express the package boundary rather than tying configuration to a specific repository. This marker does not need to be a repository.

### 5.3. When No Package Is Specified

With the annotations considered here, if no explicit scope is provided, the scanning starting point is typically the package of the configuration class carrying the annotation. Thus, the location of the configuration class has practical impact.

Example:

```text
example.configuration
    CustomerJpaRepositoriesConfiguration

example.customer.jpa
    JpaCustomerRepository
```

The two packages are different branches. If configuration only scans from `example.configuration`, do not assume the repository in `example.customer.jpa` will be found.

In Spring Boot, default package resolution for auto-configuration follows its own rules. Distinguish that from the scope of an activation annotation added explicitly by the application.

## 6. Activating JPA Repositories and Checking Related Infrastructure

A minimal configuration at the repository-activation level can look like:

```java
@Configuration
@EnableJpaRepositories(basePackageClasses = JpaCustomerRepository.class)
class CustomerJpaRepositoriesConfiguration {
}
```

The types are imported as in the previous example. The configuration assumes appropriate JPA infrastructure is already present, including an entity manager factory, entity mappings, and required transaction support.

A simple entity to illustrate mapping boundaries:

```java
package example.customer.jpa;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class CustomerEntity {
    @Id
    private Long id;

    private String email;

    protected CustomerEntity() {
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
```

This example uses the Jakarta Persistence namespace and must sit in a dependency set supporting that namespace. It only illustrates entity metadata, not the full runtime configuration or ID generation strategy.

### 6.1. Repository Scanning and Entity Scanning Are Two Separate Tasks

`@EnableJpaRepositories` helps locate repositories. It does not by default turn every referenced class into a managed entity of every `EntityManagerFactory`.

If repository creation reaches domain processing but the entity manager does not recognize `CustomerEntity`, the application may report an unmanaged type error. In that case, check entity mappings and the type scope managed by the factory.

In a Boot application, an appropriate entity scanning mechanism such as `@EntityScan` can be used when adjusting scope. With a manually configured factory, packages or managed types are typically set on the factory configuration itself.

Do not widen repository scanning as a substitute for fixing entity mappings on the right factory.

### 6.2. Binding to a Named Factory and Transaction Manager

When using specifically named beans:

```java
@Configuration
@EnableJpaRepositories(
        basePackageClasses = JpaCustomerRepository.class,
        entityManagerFactoryRef = "customerEntityManagerFactory",
        transactionManagerRef = "customerTransactionManager")
class CustomerJpaRepositoriesConfiguration {
}
```

Both names must point to beans with the appropriate roles. `entityManagerFactoryRef` does not accept a `DataSource` name as a substitute for an `EntityManagerFactory`.

Under default configuration, module default names may suffice for a simple application. When multiple factories or transaction managers exist, explicit references clarify which resource a repository belongs to.

Simply placing `@Primary` on a datasource does not fully describe the relationships among all repositories, entity manager factories, and transaction managers.

## 7. Activating Imperative MongoDB Repositories

Suppose the model and repository are placed in a dedicated MongoDB package:

```java
package example.customer.mongo;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
public class CustomerDocument {
    @Id
    private String id;

    private String email;

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
```

```java
package example.customer.mongo;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface MongoCustomerRepository
        extends MongoRepository<CustomerDocument, String> {
}
```

The activation configuration can be:

```java
package example.configuration;

import example.customer.mongo.MongoCustomerRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration
@EnableMongoRepositories(
        basePackageClasses = MongoCustomerRepository.class,
        mongoTemplateRef = "customerMongoTemplate")
public class CustomerMongoRepositoriesConfiguration {
}
```

The example assumes a MongoDB operations bean named `customerMongoTemplate` has already been configured with the appropriate client, database, and mapping.

`mongoTemplateRef` points to the MongoDB operations infrastructure the repository needs, not merely a `MongoClient` bean name. If the application has only the appropriate default template, specifying a custom reference name may not be needed.

Enabling repositories does not automatically create collections under every policy, build all indexes, or enable auditing. Those capabilities have their own configurations and execution paths.

## 8. Reactive MongoDB Uses Its Own Annotation

A reactive repository may take this form:

```java
package example.customer.mongoreactive;

import example.customer.mongo.CustomerDocument;
import org.springframework.data.mongodb.repository.ReactiveMongoRepository;

public interface ReactiveCustomerRepository
        extends ReactiveMongoRepository<CustomerDocument, String> {
}
```

Corresponding configuration:

```java
package example.configuration;

import example.customer.mongoreactive.ReactiveCustomerRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.repository.config.EnableReactiveMongoRepositories;

@Configuration
@EnableReactiveMongoRepositories(
        basePackageClasses = ReactiveCustomerRepository.class,
        reactiveMongoTemplateRef = "customerReactiveMongoTemplate")
public class CustomerReactiveMongoRepositoriesConfiguration {
}
```

The `customerReactiveMongoTemplate` bean must provide the corresponding reactive infrastructure. An imperative `MongoTemplate` is not a drop-in replacement for a reactive template.

The application needs dependencies, drivers, and configurations aligned with that model. Do not enable both imperative and reactive “just to be safe.” If both are genuinely needed, separate repository scopes and specify resources clearly for each path.

The example reuses a document type to illustrate metadata. In a real project, verify mappings, converters, and model requirements for the chosen access paths.

## 9. Distinguishing Commonly Confused Mechanisms

| Mechanism | Primary purpose | Key distinction |
| --- | --- | --- |
| `@ComponentScan` | Discovers components and configuration classes by container rules | Does not synthesize implementations for arbitrary repository interfaces |
| `@Enable...Repositories` | Activates module repository discovery and creation | Does not replace all connection or mapping configuration |
| Entity/document metadata | Tells the module how to represent the persistence model | Does not provide repository beans if infrastructure is not activated |
| `@RepositoryDefinition` | Defines domain and ID for an interface in a supported declarative way | Still requires repository discovery and creation mechanisms |
| `@NoRepositoryBean` | Marks intermediate interfaces to skip direct repository bean creation | Does not disable concrete repositories extending it |
| Auditing activation annotations | Enables module-specific auditing metadata support | Not a mechanism to turn on repository scanning |
| Transaction management configuration | Coordinates calls within appropriate transaction boundaries | Does not automatically discover repository interfaces |

### 9.1. Is `@Repository` Needed on the Interface?

For repository interfaces recognized by Spring Data via repository scanning, adding `@Repository` is usually unnecessary just to create the proxy.

Conversely, putting `@Repository` on an interface and enabling only component scanning does not replace the store's repository factory. The container needs a mechanism that knows how to create an implementation for that contract.

### 9.2. Generic Base Interfaces Must Be Classified Correctly

Example shared base:

```java
import java.util.Optional;

import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface LookupRepository<T, ID> extends Repository<T, ID> {
    Optional<T> findById(ID id);
}
```

This interface exists for inheritance. Concrete repositories supply the actual domain and ID types. `@NoRepositoryBean` prevents treating the base as a target repository needing a bean created directly.

When multiple store modules are on the classpath, concrete repositories also need sufficiently clear signals and configuration for the right module to claim them. Not every interface extending a shared abstraction automatically belongs to the module you intend.

## 10. Applications with Multiple Stores

When both Spring Data JPA and MongoDB are present, the infrastructure must determine which repository belongs to which module. Relevant criteria can include module-specific extended interfaces, domain metadata, and configuration scopes.

A clear structure:

```text
example.customer.jpa
    CustomerEntity
    JpaCustomerRepository

example.customer.mongo
    CustomerDocument
    MongoCustomerRepository
```

Each configuration then points to its respective package and infrastructure as in the individual examples above.

Avoid:

- Two annotations scanning the same broad package unintentionally.
- Generic interfaces lacking clear classification signals when multiple stores participate.
- Domains carrying metadata from multiple modules without clear mapping design and factory selection.
- Assuming JPA and MongoDB repositories with the same name will always be disambiguated according to business intent.

Bean names must also be considered. Two repositories in different packages sharing the same simple name may run into naming issues under the active naming configuration. Do not assume different packages automatically resolve all bean name conflicts.

If a domain needs multiple storage forms, you can separate persistence models and use adapters. You do not need to force a single repository bean to handle every kind of store.

## 11. Multiple Data Sources Within the Same Store

The issue does not occur only with two different technologies. Two JPA datasources or two MongoDB databases also require clear repository boundaries.

Example of an application with sales data and audit data via JPA:

| Repository group | Package | Entity manager factory | Transaction manager |
| --- | --- | --- | --- |
| Sales | `example.sales.repository` | `salesEntityManagerFactory` | `salesTransactionManager` |
| Audit | `example.audit.repository` | `auditEntityManagerFactory` | `auditTransactionManager` |

Sales configuration:

```java
@Configuration
@EnableJpaRepositories(
        basePackages = "example.sales.repository",
        entityManagerFactoryRef = "salesEntityManagerFactory",
        transactionManagerRef = "salesTransactionManager")
class SalesRepositoriesConfiguration {
}
```

Audit configuration:

```java
@Configuration
@EnableJpaRepositories(
        basePackages = "example.audit.repository",
        entityManagerFactoryRef = "auditEntityManagerFactory",
        transactionManagerRef = "auditTransactionManager")
class AuditRepositoriesConfiguration {
}
```

This is a dedicated approach for a two-repository-group context. The factories and transaction managers must be declared to match each group's datasource and entity mappings.

With MongoDB, the same idea is expressed using repository scopes and the corresponding templates. Do not copy the `entityManagerFactoryRef` attribute onto a MongoDB annotation; use the attribute provided by the MongoDB module.

`@Qualifier` at injection sites can pick among matching beans, but it cannot fix a repository that was already created with the wrong factory or template. Resource relationships must be configured properly at repository creation time.

Similarly, two repositories using two different transaction managers do not automatically form a single atomic transaction spanning both just because they are invoked inside the same service.

## 12. Coordinating with Spring Boot Auto-Configuration

Spring Boot can activate repositories based on dependencies, default packages, and corresponding configuration conditions. For applications following standard structure, writing `@Enable...Repositories` explicitly is not always required.

Before adding explicit configuration, identify the reason:

- Repositories reside outside the default scope to be used.
- Multiple data sources or multiple templates are needed.
- Explicit package boundaries between modules are required.
- Customizing the factory, base class, or other module-supported attributes is needed.

Boot has auto-configuration conditions to coordinate or back off when the application supplies its own configuration. Exact conditions depend on the module and version. Do not assume “adding `@Enable...Repositories` always causes duplicates” or “Boot always resolves every overlapping configuration automatically.”

If behavior differs from expectations, inspect the auto-configuration condition evaluation report, loaded configuration classes, and bean registration sources. The goal is to locate the exact configuration responsible for creating the repository.

Do not enable bean overriding simply to silence a conflict message without determining the cause. A context that boots because a later bean overwrote an earlier one may still use the wrong data resource.

## 13. Configuration Attributes to Check by Module

Beyond package scope and infrastructure references, an activation annotation can provide options such as candidate filters, query lookup strategies, repository base classes, factory bean classes, or nested repository handling.

Some capabilities exist only in certain modules or specific version lines. For example, when reading JPA bootstrap configuration, inspect JPA's attributes and semantics rather than assuming MongoDB shares the exact same options.

When customizing, answer:

1. What specific problem needs to be solved?
2. Which annotation and package does this attribute belong to?
3. Do the module and version in use support it?
4. Does the change affect scan scope, bean creation, or initialization timing?
5. Could it bind the repository to an unintended piece of infrastructure?

Change options only when needed. Minimal configuration with clear boundaries is usually easier to verify than a list of attributes copied from unrelated examples.

## 14. Diagnosing Errors by Stage

| Symptom | Stage to inspect | What to check |
| --- | --- | --- |
| No repository bean to inject | Configuration, scanning, or candidate detection | Was config loaded, is the package right, was the interface excluded |
| Missing entity manager factory or template | Infrastructure binding and bean creation | Reference names, bean types, resource configuration |
| Domain is not managed | Factory mapping | Entity/document and managed types of the right module |
| Multiple matching beans found | Registration and injection | Are there truly multiple repositories or overlapping scans of one candidate |
| Duplicate bean name | Scanning and naming | Overlapping scopes, repeated configurations, two interfaces sharing a simple name |
| Module cannot be determined for repository | Classification in multi-store setup | Module-specific interfaces, domain metadata, and packages |
| Query creation fails | Query initialization | Property names, operators, query annotations, and return types |
| Bean exists, but first operation fails to connect | Runtime resource usage | Client, driver, URL, credentials, and store environment |

### 14.1. Read the Root Cause

A message saying a service could not be injected may only be a downstream symptom. The deeper root cause could be a repository failing to initialize, a bad query, or an entity manager unaware of the domain type.

Conversely, if a repository was never scanned, editing a query annotation will not solve the missing bean.

### 14.2. Do Not Rely Solely on the Count of Found Repositories

Logs reporting that a certain number of repositories were found are useful for confirming scan scope. They do not prove that every repository uses the right database or that business operations run properly.

If a repository is pointed at the wrong template yet can still be instantiated, data errors may only appear when executing queries. Verify the actual underlying infrastructure as well.

## 15. Procedure for Verifying an Activation Configuration

### Step 1: Identify a Repository Group

Note the store, imperative/reactive model, package, and corresponding domain types. With multiple data sources, also note the group's target resource.

### Step 2: Choose the Responsible Mechanism

Decide whether this group is managed by appropriate auto-configuration or explicit configuration. Determine how the configuration class enters the context.

### Step 3: Bound the Scan Scope

Prefer packages with clear boundaries. Use `basePackageClasses` when you want type references and easier refactoring. Properly mark base interfaces that should not produce beans directly.

### Step 4: Wire the Right Resources

For JPA, confirm the entity manager factory, entity mappings, and transaction manager. For MongoDB, confirm the template, client/database, and mappings. For other modules, use the infrastructure that module requires.

### Step 5: Verify Both Registration and Execution

Confirm the bean can be created and injected. Then execute a meaningful data operation along with a derived query if the application uses them. When multiple sources exist, use distinguishing data to catch repositories hitting the wrong source.

### Step 6: Verify Boundaries in Complex Setups

Confirm packages do not overlap unintentionally, bean names do not collide, and services use the intended transaction manager per design. Also test cases where a module or configuration is disabled if the application uses environment-specific selection.

## 16. Practice Scenario

An application has its main class in `example.application`, customer repositories in `example.customer.jpa`, and a configuration class in `example.infrastructure`. The team adds `@EnableJpaRepositories` with no parameters to the configuration class, yet still cannot inject the repository.

There are two independent issues to verify:

1. Is `example.infrastructure` component-scanned or imported into the context?
2. If the configuration is loaded, does the annotation's default package include `example.customer.jpa`?

An intentional fix ensures the configuration is imported and sets `basePackageClasses = JpaCustomerRepository.class`. Afterward, you must still verify that the JPA infrastructure manages `CustomerEntity`.

If the team later adds MongoDB for other data, create separate package boundaries and templates. Do not widen every annotation to `example` just to find more interfaces, as doing so can introduce wrong-module candidates or overlapping scans.

## 17. Self-Check Questions

### Question 1

Can you add only `spring-data-commons` and use `@EnableJpaRepositories` to connect to a database?

**Suggested answer:** No. You need the JPA module along with appropriate data infrastructure. Commons provides the shared foundation, not full store implementations.

### Question 2

Does `basePackageClasses = SomeRepository.class` mean only that single interface is scanned?

**Suggested answer:** No. The type is used to determine the package to scan; other matching candidates within that scope can still be detected.

### Question 3

Why might adding repository scanning fail to fix an unmanaged entity error?

**Suggested answer:** Repository scanning and configuring managed entities for an entity manager factory are two separate concerns. You must fix the mapping or entity scope on the right factory.

### Question 4

Can `mongoTemplateRef` be pointed directly at a `MongoClient` bean?

**Suggested answer:** No. That attribute requires an appropriate MongoDB operations infrastructure bean, not just a connection client.

### Question 5

To switch from imperative to reactive MongoDB, is it enough to keep `@EnableMongoRepositories` and change return types?

**Suggested answer:** No. You need a reactive repository, activation annotation, template, driver, and corresponding configuration.

### Question 6

Why doesn't `@Qualifier` on a service fix a repository bound to the wrong entity manager factory?

**Suggested answer:** Qualifiers select which bean to inject, whereas the factory was already chosen in the repository-creation configuration. You must fix the resource relationship where the repository is registered.

### Question 7

Spring Boot is already creating repositories correctly. Is it mandatory to add explicit activation annotations?

**Suggested answer:** No. Add them only when specific configuration is needed, and check how auto-configuration coordinates with that configuration for the module in use.