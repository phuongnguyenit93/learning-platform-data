# Auto-configuration in Spring Boot

## Lesson Objectives

A Spring Boot application can use repositories without manually declaring an implementation and without adding repository activation annotations in typical cases. That comes from the coordination between Boot's auto-configuration, the Spring Data module for the data store, and the shared infrastructure in Spring Data Commons.

Auto-configuration does not mean Boot creates repositories for every interface appearing in a project. It only applies configuration when classpath, bean, property, and repository discovery scope conditions match.

This lesson belongs to the **Repository Activation** chapter of the SPRING_DATA_COMMONS module. After this lesson, you will be able to:

- Explain the distinct roles of Boot, Commons, and the store module.
- Identify the conditions required for repositories to be auto-registered.
- Place application classes, repositories, and domain types into appropriate scan scopes.
- Distinguish component scanning from repository scanning and entity scanning.
- Use the conditions report to analyze repository initialization errors.
- Recognize when part of the configuration needs to switch to explicit declaration.

The Java examples and JPA properties below follow the Spring Boot 3.x API layout with Jakarta Persistence. When applying them to a different Boot line, use dependencies, imports, and properties compatible with that line.

## 1. Three Components Coordinating to Create Repositories

| Component | Primary responsibility |
| --- | --- |
| Spring Data Commons | Provides repository contracts, metadata, and shared infrastructure for building repositories. |
| Specific Spring Data module | Integrates factories, mappings, and access execution with JPA, MongoDB, or the corresponding technology. |
| Spring Boot | Evaluates conditions and auto-configures appropriate integration components for the application. |

Example with JPA:

~~~text
JPA dependency on the classpath
    + appropriate application configuration
    + persistence infrastructure meeting conditions
    + repository within discovery scope
        -> JPA module registers the repository
        -> infrastructure creates bean/proxy
        -> service can inject the interface
~~~

Commons does not pick a database for the repository on its own. Nor does Boot bypass the store module to execute CRUD through a single generic mechanism across all technologies.

With only the `spring-data-commons` dependency, code can import `Repository`, `CrudRepository`, or `Pageable`. That is not enough for Boot to create a JPA or MongoDB repository capable of accessing data.

## 2. How Does @SpringBootApplication Participate?

In a typical case, the startup class has:

~~~java
@SpringBootApplication
public class LibraryApplication {
}
~~~

This annotation combines foundational roles, including:

- Boot application configuration.
- Enabling the auto-configuration mechanism.
- Component scanning scoped to the application class's package, unless customized.

`@EnableAutoConfiguration` within this mechanism brings eligible auto-configurations into configuration processing. Those configurations in turn carry conditions to decide which parts are applied.

You can visualize it as:

~~~mermaid
flowchart TD
    A["SpringBootApplication and environment configuration"] --> B["Evaluate auto-configurations"]
    B --> C["Classpath, bean, and property conditions"]
    C --> D["Integration configuration for store module"]
    D --> E["Detect repository interfaces"]
    E --> F["Module metadata and factory"]
    F --> G["Repository bean and proxy"]
    G --> H["Inject into service or runner"]
~~~

This is a logical responsibility diagram. Bean definition registration, condition evaluation, and instance creation do not always happen in neat sequential blocks matching the diagram's exact order.

### A Starter Is Not an Activation Annotation

A starter brings a related set of dependencies into the project. It satisfies classpath prerequisites so auto-configuration can match, but it does not replace all remaining conditions.

For example, having the JPA starter without the required datasource configuration can still prevent the application from starting. Having both starter and datasource while the repository sits outside the scan scope can still leave that interface unregistered.

## 3. Conditions Boot Typically Evaluates

Auto-configurations may check the following condition groups:

| Condition group | Typical question |
| --- | --- |
| Classpath | Are the required module, driver, or integration libraries present? |
| Infrastructure beans | Is an appropriate datasource, persistence factory, or connection bean available? |
| Properties | Is that auto-configuration feature currently enabled? |
| Application-provided config | Has the application already declared the component Boot intends to supply? |
| Application context | Do the application type and other conditions match? |

Not every module uses the exact same set of conditions. Inspect the specific configuration of the chosen technology.

### Bean Conditions Do Not Equal Successful Data Access

A connection bean may be created or declared without proving every query will succeed. Configuration can be valid for bean creation while having incorrect credentials, mappings, or queries.

Similarly, an auto-configuration matching its conditions does not prove every repository and query method is valid. Factory initialization or the first invocation may still uncover problems.

### Boot Can Back Off When the Application Configures Components Itself

Many auto-configurations use conditions like “no matching bean exists yet” to provide default setup. When the application explicitly declares the corresponding component, that default may no longer be created.

For example, an application-provided `DataSource` can cause default `DataSource` creation to back off, while JPA auto-configuration continues to use that `DataSource` if its conditions are satisfied.

Therefore, do not apply a rule such as “adding one manual configuration bean disables all auto-configuration.” Inspect the exact conditions of each piece.

## 4. Minimal Example: Automatically Detected Repository

### 4.1. Practice Dependencies

Assume a Maven project already has an appropriate parent or BOM for dependency management. The dependencies snippet for the example is:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>

    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

The JPA starter brings the JPA integration module into the project; Commons arrives via the transitive Spring Data dependencies. No separate Commons version needs to be added for repository detection.

The XML snippet covers dependencies only, not the full Maven configuration. The project still needs build and Java settings matching the Boot version in use.

### 4.2. Package Structure

~~~text
com.example.library
    LibraryApplication
    domain
        Book
    repository
        BookRepository
~~~

The application class sits in the parent package `com.example.library`. Under typical Boot setup, the subpackages containing repositories and entities fall within the default scope.

### 4.3. Book Entity

File `domain/Book.java`:

~~~java
package com.example.library.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "library_book")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String title;

    protected Book() {
    }

    public Book(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
~~~

The entity is managed by JPA. It does not need `@Component` to become a JPA-mapped type.

### 4.4. Repository Interface

File `repository/BookRepository.java`:

~~~java
package com.example.library.repository;

import com.example.library.domain.Book;
import org.springframework.data.repository.CrudRepository;

public interface BookRepository
        extends CrudRepository<Book, Long> {
}
~~~

There is no `@Repository` and no application-written implementation class.

The interface is a repository candidate through Commons's inheritance hierarchy. The JPA module integrated by Boot uses the corresponding repository mechanism to register and create the bean.

An interface using a valid `@RepositoryDefinition` can also be detected via the repository mechanism. That still requires an appropriate module and scanning scope.

### 4.5. Practice Database Configuration

File `application.yml`:

~~~yaml
spring:
  main:
    web-application-type: none

  datasource:
    url: jdbc:h2:mem:repository_boot;DB_CLOSE_DELAY=-1
    username: sa
    password: ""

  jpa:
    hibernate:
      ddl-auto: create-drop
~~~

The example uses in-memory H2 and creates/drops the schema along with the application lifecycle. This is configuration for an isolated practice environment; data is not designed to persist across JVM runs.

`ddl-auto` controls schema handling via JPA/Hibernate integration, not a Commons property for enabling repositories.

### 4.6. Application Class Verifying Bean Injection and Basic Call

File `LibraryApplication.java`:

~~~java
package com.example.library;

import com.example.library.repository.BookRepository;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class LibraryApplication {

    public static void main(String[] args) {
        SpringApplication.run(
            LibraryApplication.class,
            args
        ).close();
    }

    @Bean
    ApplicationRunner repositoryProbe(BookRepository repository) {
        return args -> {
            long count = repository.count();

            System.out.println(
                "Repository injected; book count = " + count
            );
        };
    }
}
~~~

This console application runs the runner and then closes the context when `SpringApplication.run(...)` returns. Closing immediately after the runner is a choice for a one-off practice example.

In the structure above, `@EnableJpaRepositories` or `@EntityScan` does not need to be added because the packages are already within the default scope and integration conditions match.

Expected output on a fresh schema with no data:

~~~text
Repository injected; book count = 0
~~~

A constructor or bean parameter receiving the repository proves the bean was registered and is injectable. Completing the `count()` call further verifies one basic data access operation. It does not yet verify all derived queries, projections, or other unused features.

## 5. Three Commonly Confused Types of Scanning

| Mechanism | Primary target found | Examples |
| --- | --- | --- |
| Component scanning | Regular Spring components. | Services, controllers, configurations. |
| Repository scanning | Candidate repository interfaces for the module. | BookRepository. |
| Entity scanning in JPA | Entity types and related mappings. | Book annotated with @Entity. |

They may all use the application class's parent package under default configuration, but that does not make them the same mechanism.

### 5.1. scanBasePackages Does Not Expand All Types of Scanning

Suppose the application starts in `com.example.launcher`, while repositories and entities live in `com.acme.catalog`.

Declaring only:

~~~java
@SpringBootApplication(
    scanBasePackages = {
        "com.example.launcher",
        "com.acme.catalog"
    }
)
~~~

expands component scanning, but does not automatically expand entity scanning or Spring Data repository scanning to the same list.

This is a common cause of situations where a service is found yet the repository it needs has no bean, or where repositories have their own scan config yet entities still remain unmanaged by JPA.

### 5.2. Use Explicit Configuration When Packages Do Not Follow Default Layout

In that out-of-package scenario, each scope can be specified explicitly. The example below uses Spring Boot 3.x imports:

~~~java
package com.example.launcher;

import com.acme.catalog.domain.Book;
import com.acme.catalog.repository.BookRepository;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@SpringBootApplication(
    scanBasePackages = {
        "com.example.launcher",
        "com.acme.catalog.service"
    }
)
@EntityScan(basePackageClasses = Book.class)
@EnableJpaRepositories(
    basePackageClasses = BookRepository.class
)
public class LauncherApplication {

    public static void main(String[] args) {
        SpringApplication.run(LauncherApplication.class, args);
    }
}
~~~

This is an alternative scenario in which Book, BookRepository, and the service actually reside in the stated `com.acme.catalog` packages. Do not place this example alongside the default configuration and treat both as mandatory.

`basePackageClasses` uses the package of the passed class or interface as the scanning anchor. It does not mean only that single type is scanned.

With JPA repositories explicitly enabled, Boot can back off on repository auto-configuration according to its conditions while still supplying other appropriate infrastructure parts. Understand the boundary of the part you took responsibility for configuring.

### 5.3. @Repository Cannot Fix an Incorrect Repository Scan Scope

Putting the `@Repository` stereotype on an arbitrary interface does not make component scanning automatically generate implementations for abstract methods.

Spring Data repositories must be detected and created by the module's registrar/factory. If the module is missing or the scope is wrong, adding the stereotype does not replace the missing mechanism.

## 6. Properties That Can Alter Auto-Configuration

### 6.1. Disabling JPA Repository Auto-Configuration

In a Spring Boot 3.x example:

~~~yaml
spring:
  data:
    jpa:
      repositories:
        enabled: false
~~~

This property prevents Boot's JPA repository auto-configuration from activating under its corresponding condition.

It does not mean all JPA access is disabled, nor is it a global switch disabling `@EnableJpaRepositories` explicitly declared by the application. Explicit configuration has its own responsibilities and conditions.

When repositories disappear after switching profiles or environments, check the effective property value, not just the contents of a single configuration file you currently have open.

### 6.2. Changing Repository Bootstrap Timing

With JPA integration in the illustrated Boot line:

~~~yaml
spring:
  data:
    jpa:
      repositories:
        bootstrap-mode: default
~~~

Commonly used modes include:

| Mode | General meaning |
| --- | --- |
| default | Initializes repositories eagerly as usual, subject to other related conditions or configurations. |
| lazy | May defer actual repository initialization until first use. |
| deferred | Defers initialization and performs it during the corresponding context refresh phase. |

Changing bootstrap mode can change when query or mapping errors surface. It does not turn an invalid repository into a valid one.

With lazy initialization, the application starting up or receiving an injected proxy does not necessarily verify all execution paths. Observe the moment the repository is actually used.

### 6.3. Exclusions and Profiles Also Affect Outcomes

An application can exclude an auto-configuration via annotation attributes or configuration properties. Profiles can also alter datasources, repository features, or created beans.

Do not remove every exclusion or enable every auto-configuration blindly to fix an error. First identify what was excluded and whether that was intentional for the application.

Auto-configuration class names, package locations, and supported properties can differ across Boot lines. Match your project's exact dependency line when reading reports or declaring exclusions.

## 7. Reading the Conditions Evaluation Report

You can enable Boot's debug mode to receive the conditions report, for example in practice configuration:

~~~yaml
debug: true
~~~

This is a root-level configuration property. It is not a Commons-specific property and does not automatically enable verbose logging for every library.

The report typically distinguishes sections such as:

- **Positive matches**: auto-configurations or conditional components whose conditions matched.
- **Negative matches**: conditions that did not match, along with reasons.
- **Exclusions**: configurations intentionally excluded.

### 7.1. Read the Report Against Specific Questions

For a JPA repository that failed to inject, you can ask in order:

1. Did datasource configuration match?
2. Did persistence/JPA configuration meet its conditions?
3. Did JPA repository configuration match or back off?
4. If it backed off, what replacement configuration or bean did the application already provide?
5. Is the specific repository within the scan scope and created successfully?

A negative match does not by itself prove an error. For example, MongoDB configuration not matching is normal in a JPA-only application.

A negative match on default creation can also be expected when the application provided the corresponding component itself.

### 7.2. A Positive Match Is Not the Final Verdict

A configuration whose conditions match can still fail during bean creation if a repository has an invalid query method.

Continue reading the root-cause exception, repository scanning logs, and bean creation details. The conditions report helps explain “why a configuration was or was not applied,” rather than replacing full startup diagnostics.

### 7.3. Record the Failing Environment

When comparing development machines, tests, and deployment environments, check:

- Whether the same application modules and actual dependencies are present.
- Effective profiles, startup arguments, and configuration values.
- Explicit configurations imported into the context.
- Whether the running artifact is the expected build.

Do not reason from a single YAML file if the environment also uses environment variables, command-line arguments, or other configuration sources.

## 8. When Is Partial Manual Configuration Needed?

Auto-configuration fits standard layouts and common needs. The following cases typically require clearer explicit decisions:

| Case | What needs to be clarified |
| --- | --- |
| Repository outside default package. | Repository scan scope. |
| Entity outside default package. | Entity discovery scope. |
| Multiple datasources or persistence units. | Infrastructure beans and which repository set belongs to each source. |
| Multiple Spring Data modules simultaneously. | Which repository is managed by which module. |
| Custom factory or base implementation. | Factory configuration and how defaults back off. |
| Application intentionally disables repository auto-configuration. | Replacement configuration and the responsibilities the application assumes. |

### 8.1. Multiple Datasources Are Not Assigned by Package Name Automatically

Having multiple `DataSource`s does not mean Boot automatically knows which repository belongs to which database solely from directory or interface names.

An explicit JPA configuration may need to specify:

~~~java
@EnableJpaRepositories(
    basePackages = "com.example.catalog.repository",
    entityManagerFactoryRef = "catalogEntityManagerFactory",
    transactionManagerRef = "catalogTransactionManager"
)
~~~

The snippet above only illustrates repository binding. The referenced beans must actually be configured and must manage the corresponding entities and datasource.

One `DataSource` marked as default or primary does not solve the entire multi-persistence-unit problem on its own.

### 8.2. Multiple Modules Do Not Erase Data Store Boundaries

JPA and MongoDB can coexist in one application. Matching auto-configurations for both do not guarantee every generic repository is assigned as intended.

Check specialized interfaces, domain mapping annotations, and repository configuration scopes. When scan regions overlap or a domain carries signals from multiple technologies, the infrastructure may fail to determine the right module.

Commons provides the detection foundation and metadata; application configuration must still keep boundaries clear.

### 8.3. A Ready Repository Does Not Mean Every Feature Is Enabled

Auditing, custom extensions, special mappings, or module-specific mechanisms may require additional configuration.

For instance, a JPA repository being auto-created does not prove JPA auditing has been enabled properly. Metadata annotations such as creation timestamps or modifier tracking only take effect under the corresponding integration mechanism and configuration.

## 9. Categorizing Common Errors

| Symptom | First area to inspect |
| --- | --- |
| No bean for repository interface. | Module on classpath, scan region, enabled/disabled properties, and explicit configuration. |
| Unable to configure datasource. | URL, driver, embedded database dependency, and effective property values. |
| JPA reports unmanaged type. | @Entity, JPA namespace, entity scanning, and related persistence unit. |
| Repository query creation error. | Property names, method signatures, and module query capabilities. |
| Duplicate bean definitions or overlapping repository configs. | Scan regions and imported configurations. |
| Multiple matching beans for injection. | Actual bean types, qualifiers, and repository/datasource design. |
| App starts up, then fails on first call. | Lazy bootstrap, mappings, or queries verified only upon use. |
| NoSuchMethodError during initialization. | Compatibility of dependency set and runtime classpath. |

Isolation should proceed from the concrete symptom:

~~~text
No bean?
    -> registration conditions and scope

Bean definition exists, but creation fails?
    -> factory, mapping, query, or infrastructure

Created, but call fails?
    -> data access, lazy loading, or execution logic
~~~

Do not add multiple activation annotations simultaneously on a trial-and-error basis until the app runs. Doing so can create overlapping scan regions and mask the original configuration cause.

## 10. Distinguishing Test Environments from the Full Application

A JPA test slice has its own set of auto-configurations and test settings. It may use a different datasource, context scope, or data than the full application.

Therefore:

- A passing repository test is evidence for that test context.
- It does not prove the deployment profile has the same datasource and dependency set.
- A test that does not instantiate services also does not verify how the full application wires all components.
- Failures that appear only when running the full application must be investigated using that application's actual configuration.

When comparing results, note clearly whether you are verifying repository registration, proxy initialization, database access, or the behavior of a specific query. These verification levels are related, not identical.

## 11. Practice Exercises

### Exercise 1: Designing Packages for Defaults

An application has its startup class in `com.example.shop`. Place services, repositories, and entities in subpackages so that default mechanisms can discover the appropriate components.

Explain why the repository does not need a manual implementation class and why the entity does not need @Component.

### Exercise 2: Finding the Cause When Services Exist but Repositories Do Not

The application class resides in `com.example.launcher`. Services, repositories, and entities reside in `com.acme.catalog`. The application only adds scanBasePackages to scan `com.acme.catalog`.

Identify:

1. Which scope was expanded.
2. Which two types of scanning were not configured by that change alone.
3. How this can be fixed via package layout or explicit configuration.

### Exercise 3: Reading a Negative Match

The report states that repository auto-configuration did not apply because the application already has a corresponding repository configuration.

Before treating this as an error, locate the replacement configuration and determine whether it scans the right repositories. A default backing off can be the intended behavior of the design.

### Exercise 4: Distinguishing Auto-Configuration from Successful Access

An application injects a repository successfully, yet the first call raises a query error. Explain why that does not contradict auto-configuration having been applied.

Consider bootstrap mode, query verification timing, and the root cause of the error.

Auto-configuration connects matching conditions into a working configuration. To use this mechanism properly, make sure you see clearly which module provides storage capabilities, which repositories lie within registration scope, and which configuration actually takes effect at runtime.
