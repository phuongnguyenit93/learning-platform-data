# Repository Not Found or Wrong Repository Type Scanned

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish between an undetected repository error and a repository bound to the wrong Spring Data module.
- Determine Spring Boot's default package scanning scope and the scanning scope of `@EnableNeo4jRepositories`.
- Configure repository packages using `basePackages` or `basePackageClasses`.
- Distinguish repository scanning from entity scanning.
- Declare repositories with Neo4j-specific types to avoid ambiguity when multiple Spring Data modules are on the classpath.
- Use `@NoRepositoryBean` properly for generic base repositories.
- Detect overlapping package scans, filters excluding the wrong repositories, and disabled auto-configuration.
- Diagnose errors using startup logs, the condition evaluation report, and ApplicationContext inspection.

## 1. Identifying Two Distinct Error Categories

When Spring Data Neo4j (SDN) fails to create a repository bean, the error typically falls into one of two categories:

**Repository is not detected**

Spring does not create a bean for the repository interface. When injected into a service or test, the application may report:

```text
NoSuchBeanDefinitionException:
No qualifying bean of type 'com.example.graph.PersonRepository' available
```

The root cause usually lies in package scanning, repository configuration, dependencies, or filters.

**Repository is detected but bound to the wrong store**

The application has multiple Spring Data modules, such as JPA and Neo4j. A repository using a generic interface like `CrudRepository` may not clearly indicate which module it belongs to. Spring Data switches to strict repository configuration mode to classify repositories. If information about the repository and domain class is insufficient, the repository may be skipped or configured against the wrong store.

These two errors require different checks. If the bean does not exist at all, check scanning first. If the logs state that multiple store modules coexist or a repository's store cannot be determined, check the repository type and annotations on the domain class.

## 2. Which Package Does Spring Boot Scan for Repositories?

When using Spring Boot, auto-configuration scans repositories within the auto-configuration packages by default. Typically, the root package is derived from the class annotated with `@SpringBootApplication` or `@EnableAutoConfiguration`.

Example structure:

```text
com.example.app
├── Application.java
├── domain
│   └── Person.java
└── repository
    └── PersonRepository.java
```

If `Application.java` resides in the `com.example.app` package, the subpackages `domain` and `repository` are within the default scope.

Example startup class:

```java
package com.example.app;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class Application {

    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

A common mistake is placing the startup class too deep:

```text
com.example.app.bootstrap
└── Application.java

com.example.app.graph.repository
└── PersonRepository.java
```

The `com.example.app.bootstrap` package does not cover the sibling package `com.example.app.graph.repository`. Default auto-configuration scanning does not walk up to the parent package and back down into other branches.

The usual fix is to place the startup class in a common root package:

```text
com.example.app
├── Application.java
├── bootstrap
└── graph
    └── repository
```

If you cannot move the startup class, explicitly declare the repository package via `@EnableNeo4jRepositories`.

## 3. Default Scope of @EnableNeo4jRepositories

`@EnableNeo4jRepositories` enables SDN's repository infrastructure. When neither `value`, `basePackages`, nor `basePackageClasses` is specified, Spring scans the package containing the annotated configuration class.

Example:

```java
package com.example.app.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableNeo4jRepositories
public class Neo4jRepositoryConfiguration {
}
```

In this example, the default scanned package is `com.example.app.config`, not automatically all of `com.example.app`.

If repositories reside in `com.example.app.graph.repository`, specify the package explicitly:

```java
@Configuration
@EnableNeo4jRepositories(
    basePackages = "com.example.app.graph.repository"
)
public class Neo4jRepositoryConfiguration {
}
```

Multiple packages can be passed:

```java
@Configuration
@EnableNeo4jRepositories(
    basePackages = {
        "com.example.app.graph.person",
        "com.example.app.graph.organization"
    }
)
public class Neo4jRepositoryConfiguration {
}
```

`value` is an alias for `basePackages`, so do not declare both attributes simultaneously on the same annotation.

## 4. Using basePackageClasses to Avoid Misspelled Package Names

Package strings in `basePackages` easily break during refactoring. SDN supports `basePackageClasses` as a type-safe Java approach.

Create a marker interface in the repository package:

```java
package com.example.app.graph.repository;

public interface Neo4jRepositoryPackage {
}
```

Use the marker class:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableNeo4jRepositories(
    basePackageClasses = Neo4jRepositoryPackage.class
)
public class Neo4jRepositoryConfiguration {
}
```

Spring scans the package containing `Neo4jRepositoryPackage` and its subpackages. The marker does not need any methods or business logic.

You can also use the repository interface itself as the marker:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@EnableNeo4jRepositories(
    basePackageClasses = PersonRepository.class
)
@Configuration
public class Neo4jRepositoryConfiguration {
}
```

This works well if the repository interface's package is the exact package to scan. If you need to scan multiple packages, pass multiple marker classes.

## 5. Distinguishing Repository Scanning from Entity Scanning

These two mechanisms serve different purposes:

| Mechanism | Components discovered | Annotation/configuration |
| --- | --- | --- |
| Repository scanning | Repository interfaces needing proxy beans | `@EnableNeo4jRepositories` or Boot auto-configuration |
| Entity scanning | Domain classes needing mapping | `@Node`, `@RelationshipProperties`, and `@EntityScan` when needed |

`@EntityScan` does not replace `@EnableNeo4jRepositories`. If `Person` is discovered but `PersonRepository` lies outside the repository scan package, the repository bean still will not be created.

Conversely, if the repository is created but SDN cannot map the domain class or relationship properties, check the mapping context and entity scanning.

Entity example:

```java
package com.example.app.graph.domain;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private Long id;

    private String name;

    protected Person() {
    }

    public Person(Long id, String name) {
        this.id = id;
        this.name = name;
    }
}
```

Repository:

```java
package com.example.app.graph.repository;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import com.example.app.graph.domain.Person;

public interface PersonRepository
        extends Neo4jRepository<Person, Long> {
}
```

If domain classes reside outside auto-configuration packages, configure entity scanning separately via `@EntityScan(basePackageClasses = Person.class)` according to the Spring Boot version in use.

## 6. Repositories Should Extend Neo4jRepository

When using a single Spring Data module, a repository extending `CrudRepository` can work because there is only one matching repository factory on the classpath. However, in applications with multiple modules, explicitly declare which store the repository belongs to.

Neo4j repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository
        extends Neo4jRepository<Person, Long> {
}
```

JPA repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface PersonJpaRepository
        extends JpaRepository<PersonEntity, Long> {
}
```

Store-specific interfaces help Spring Data recognize which repository belongs to Neo4j and which belongs to JPA.

Do not use the same generic interface to try to represent two persistence technologies. Each store has its own repository factory, mapping, and transaction semantics.

## 7. Strict Repository Configuration Mode with Multiple Spring Data Modules

When the classpath contains multiple repository factories, Spring Data switches to strict repository configuration mode. Common examples include applications having both:

- Spring Data Neo4j.
- Spring Data JPA.
- Spring Data MongoDB.
- Spring Data Redis.

Strict mode uses repository and domain class information to identify the matching store.

There are two primary signals:

1. The repository extends a module-specific interface, such as `Neo4jRepository` or `JpaRepository`.
2. The domain class carries a module-specific annotation, such as SDN's `@Node` or JPA's `@Entity`.

If a repository only extends `Repository<T, ID>` or `CrudRepository<T, ID>`, and the domain class has no store-distinguishing annotation, Spring Data cannot reliably determine which module owns the repository.

Ambiguous example:

```java
import org.springframework.data.repository.CrudRepository;

public interface PersonRepository
        extends CrudRepository<Person, Long> {
}
```

If only one Spring Data module is on the classpath, this interface may be bound to that module. When multiple modules are present, do not rely on this behavior. Use `Neo4jRepository` or ensure the domain class has the appropriate `@Node` annotation and does not carry conflicting annotations from another store.

## 8. Avoiding Domain Classes Annotated for Multiple Stores

A domain class carrying both JPA and SDN annotations can prevent strict mode from disambiguating when the repository uses only a generic interface.

Example to avoid when repositories need automatic classification:

```java
import jakarta.persistence.Entity;
import org.springframework.data.neo4j.core.schema.Node;

@Entity
@Node("Person")
public class Person {
    // ...
}
```

If the same class carries both `@Entity` and `@Node`, a generic repository becomes a candidate for multiple stores. Spring Data cannot uniquely infer which module to use.

Separate domain models by persistence technology:

```text
com.example.app
├── graph
│   ├── domain
│   │   └── PersonNode.java
│   └── repository
│       └── PersonGraphRepository.java
└── relational
    ├── domain
    │   └── PersonEntity.java
    └── repository
        └── PersonJpaRepository.java
```

If there is a business reason to share a model, explicitly configure repository packages and store-specific interfaces, and clearly understand the mapping constraints of each module.

## 9. Using @NoRepositoryBean for Generic Base Repositories

Applications often define a base repository to share methods or conventions across multiple repositories. Spring Data should not instantiate a bean for an intermediate interface that still retains generic type variables.

Use `@NoRepositoryBean`:

```java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.neo4j.repository.Neo4jRepository;

@NoRepositoryBean
public interface BaseGraphRepository<T, ID>
        extends Neo4jRepository<T, ID> {
}
```

Concrete repository extending the base interface:

```java
public interface PersonRepository
        extends BaseGraphRepository<Person, Long> {
}
```

Here:

- `BaseGraphRepository` is an intermediate interface and will not have a bean created directly.
- `PersonRepository` supplies the concrete domain type `Person` and ID type `Long`.
- Because the base interface extends `Neo4jRepository`, the concrete repository still carries SDN's store-specific signal.

If you forget `@NoRepositoryBean`, Spring may attempt to create a repository for the generic interface and fail to resolve a concrete domain type. If you mistakenly put this annotation on a concrete repository, Spring will ignore that repository.

## 10. Overlapping Repository Packages Across Stores

In an application using both JPA and Neo4j, do not configure both modules to scan the same broad package.

Problematic configuration example:

```java
@EnableJpaRepositories(
    basePackages = "com.example.app"
)
@EnableNeo4jRepositories(
    basePackages = "com.example.app"
)
@Configuration
public class PersistenceConfiguration {
}
```

Both registrars can see the same repository interfaces within that scope. If an interface lacks a clear store marker, strict mode warnings, skipped repositories, or bean registration conflicts may occur.

Separate packages by store:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableJpaRepositories(
    basePackages = "com.example.app.relational.repository"
)
@EnableNeo4jRepositories(
    basePackages = "com.example.app.graph.repository"
)
public class PersistenceConfiguration {
}
```

Package structure:

```text
com.example.app
├── graph
│   └── repository
│       └── PersonGraphRepository.java
└── relational
    └── repository
        └── PersonJpaRepository.java
```

If multiple Neo4j repository configurations are needed, ensure packages are intentionally partitioned and the same interface is not registered by multiple registrars.

## 11. Checking includeFilters, excludeFilters, and Nested Repositories

`@EnableNeo4jRepositories` supports `includeFilters` and `excludeFilters` to refine the set of discovered interfaces.

An include filter can narrow the candidate set further. If the filter matches no repositories, no repository beans are registered.

Example illustrating exclusion of a specific repository:

```java
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.FilterType;

@Configuration
@EnableNeo4jRepositories(
    basePackages = "com.example.app.graph.repository",
    excludeFilters = @ComponentScan.Filter(
        type = FilterType.REGEX,
        pattern = ".*LegacyRepository"
    )
)
public class Neo4jRepositoryConfiguration {
}
```

If you have no special filtering needs, remove filters and use plain package scanning. When a repository disappears after a configuration change, check the filters before modifying the domain model.

Repository interfaces nested inside another class also need attention. The `considerNestedRepositories` attribute defaults to `false`; if you intentionally place a repository inside another class, enable this attribute or move the interface to a top-level type:

```java
@EnableNeo4jRepositories(
    basePackages = "com.example.app.graph.repository",
    considerNestedRepositories = true
)
@Configuration
public class Neo4jRepositoryConfiguration {
}
```

Usually, top-level repository interfaces are easier to search, test, and organize by package.

## 12. Checking Dependencies and Auto-Configuration

Repository scanning only works when SDN's repository infrastructure is on the classpath and configuration is active.

With Spring Boot, the standard dependency is:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-neo4j")
}
```

If managing dependencies with the Spring Boot plugin or BOM, let dependency management select compatible versions. Avoid manually declaring incompatible versions of Spring Data Neo4j, Spring Data Commons, and Spring Boot.

Check the following:

- The starter or `spring-data-neo4j` is on the runtime classpath.
- Repository interfaces extend the proper API for the SDN version.
- Repository auto-configuration is not disabled by custom configuration.
- `Neo4jRepositoriesAutoConfiguration` was not accidentally excluded when relying on Boot auto-configuration.
- No other manual configuration unexpectedly replaces package scanning or repository infrastructure.
- Profiles and conditional configurations containing `@EnableNeo4jRepositories` are actually active.

If the application configures SDN manually instead of using Boot auto-configuration, explicitly declare repository scanning and the corresponding infrastructure.

## 13. Distinguishing Repository Errors from Neo4j Connection Errors

Not every Neo4j-related error is a repository scanning issue.

| Symptom | Likely cause |
| --- | --- |
| `NoSuchBeanDefinitionException` for `PersonRepository` | Repository was not discovered or was excluded from scan |
| Strict repository configuration log saying store cannot be determined | Generic interface or ambiguous domain annotations |
| `Not a managed type` or equivalent mapping error | Domain class not recognized/mapped properly or wrong API version used |
| `No qualifying bean` for `Neo4jClient` or `Neo4jTemplate` | Neo4j data auto-configuration or infrastructure beans were not created |
| Authentication/connection refused error when calling a repository method | Repository bean exists, but Driver cannot connect to Neo4j |
| Query/unknown property error when calling a method | Repository was created; check derived query, mapping, or Cypher |

If Spring starts up and injects the repository, but calling a method against Neo4j fails due to URI, credentials, or database issues, that is a connection/runtime error. Changing package scanning will not fix it.

## 14. Step-by-Step Diagnostic Workflow

When encountering a repository-not-found error, check in order:

1. **Confirm dependencies:** Verify the SDN starter or SDN library is on the runtime classpath.
2. **Identify the root package:** Locate the `@SpringBootApplication` class and the package containing the repository.
3. **Check default package scanning:** Is the repository inside the auto-configuration packages?
4. **Check manual configuration:** If `@EnableNeo4jRepositories` is present, its default package is the configuration class's package unless a base package is specified.
5. **Use marker classes:** Switch to `basePackageClasses` to avoid misspelled package strings.
6. **Check domain mapping:** Is the entity annotated with `@Node` properly and recognized by the mapping context?
7. **Check strict mode:** Does the repository extend `Neo4jRepository` or does the domain type have `@Node`?
8. **Check generic base interfaces:** Does the intermediate interface have `@NoRepositoryBean`?
9. **Check overlapping packages:** Are JPA, MongoDB, or other stores scanning the same package?
10. **Check filters and nested types:** Are include/exclude filters wrongly excluding the interface; does a nested repository need `considerNestedRepositories`?
11. **Check profiles/conditions:** Is the repository configuration disabled by a profile or conditional bean?
12. **Inspect the context:** Confirm the repository bean exists in the ApplicationContext before investigating database connectivity.

Do not change multiple configurations at once. Fix one suspected cause at a time and restart the context to confirm.

## 15. Reading Logs and the Condition Evaluation Report

When using Spring Boot, run the application with `--debug` to print the condition evaluation report. The report shows which auto-configurations were applied, skipped, or failed conditions.

Example:

```bash
./gradlew bootRun --args='--debug'
```

For a packaged application:

```bash
java -jar app.jar --debug
```

Look for relevant details:

- Whether Neo4j repository auto-configuration was applied.
- Whether another configuration already supplied repository infrastructure causing auto-configuration to back off.
- Whether the Driver, client, and template were created.
- Which repository packages are being scanned.
- Whether strict repository configuration logs appear.
- Which module a specific repository was identified as a candidate for.

The condition evaluation report explains auto-configuration decisions. It does not replace verifying package scans performed by `@EnableNeo4jRepositories` or custom registrars.

In applications with Actuator, the `conditions` endpoint can assist in inspecting the condition report if enabled and properly secured. Do not expose diagnostic endpoints on untrusted networks.

## 16. Verifying Repository Beans in ApplicationContext

You can write a small context test to confirm the repository is registered:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

@SpringBootTest
class RepositoryRegistrationTest {

    @Autowired
    ApplicationContext context;

    @Test
    void registersPersonRepository() {
        assertThat(context.getBeansOfType(PersonRepository.class))
            .hasSize(1);
    }
}
```

If you want to verify the exact bean name:

```java
assertThat(context.containsBean("personRepository")).isTrue();
```

Default bean names are typically derived from the interface name per Spring Data's bean naming rules, but when diagnosing, check by type first to avoid depending on the name.

A context test does not necessarily have to hit the database if the goal is solely to verify that the repository proxy is registered. If the test uses `@DataNeo4jTest`, configure a Neo4j test database according to the test slice's requirements.

## 17. Summary Table of Causes and Fixes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Repository lies outside Application's package | Auto-configuration package is too narrow | Move main class to root package or use `@EnableNeo4jRepositories` |
| Repository lies outside config class's package | `@EnableNeo4jRepositories` has no base package | Specify `basePackages` or `basePackageClasses` |
| Entity scan works but repository is missing | Confusing entity scan with repository scan | Configure `@EnableNeo4jRepositories` |
| Generic repository is skipped | Strict mode cannot determine the store | Extend `Neo4jRepository` |
| Domain class does not distinguish store | Missing `@Node` or ambiguous store annotations | Use SDN annotations and separate models |
| Generic base repository gets a bean created | Missing `@NoRepositoryBean` | Annotate the intermediate interface |
| Nested repository is not found | `considerNestedRepositories` defaults to false | Enable the attribute or extract as top-level interface |
| Repository disappears after adding filter | Incorrect `includeFilters` or `excludeFilters` | Remove filter or fix pattern |
| JPA and Neo4j scan the same package | Overlapping package scans | Separate packages per store |
| No Neo4j repository infrastructure | Missing dependency or auto-configuration excluded | Check starter and condition report |
| Repository bean exists but queries fail | Connection, mapping, or query error | Diagnose Driver, entity mapping, and Cypher |

## 18. Self-Check Questions

1. From which package does Spring Boot scan Neo4j repositories by default?
2. When no base package is specified, which package does `@EnableNeo4jRepositories` scan?
3. How does `basePackages` differ from `basePackageClasses`?
4. Why does `@EntityScan` not fix a missing repository bean error?
5. When does strict repository configuration mode activate?
6. Why should a repository extend `Neo4jRepository` in an application with both JPA and SDN?
7. How does the `@Node` annotation help Spring Data classify repositories?
8. Why can a domain class carrying both `@Entity` and `@Node` create ambiguity for a generic repository?
9. What role does `@NoRepositoryBean` play for generic base repositories?
10. What is the default value of `considerNestedRepositories`?
11. What problems can overlapping package scans between JPA and Neo4j cause?
12. How do you determine whether Neo4j auto-configuration was skipped?
13. How do you distinguish `NoSuchBeanDefinitionException` from an authentication error when calling a repository?
14. How can `ApplicationContext` be used to verify a repository proxy has been registered?

## References

- [Spring Boot – Working with NoSQL Technologies: Neo4j repositories](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Data Neo4j – Defining Repository Interfaces](https://docs.spring.io/spring-data/neo4j/reference/repositories/definition.html)
- [Spring Data Neo4j – Creating Repository Instances](https://docs.spring.io/spring-data/neo4j/reference/repositories/create-instances.html)
- [Spring Data Neo4j – EnableNeo4jRepositories API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/config/EnableNeo4jRepositories.html)
- [Spring Boot – Auto-configuration diagnostics](https://docs.spring.io/spring-boot/reference/using/auto-configuration.html)

## Conclusion

Repository-not-found errors usually stem from package scanning scope or repository infrastructure not being enabled. Check the package of the `@SpringBootApplication` class, the default scope of `@EnableNeo4jRepositories`, SDN dependencies, and filters before modifying mappings.

When an application has multiple Spring Data modules, declare repositories with store-specific types via `Neo4jRepository`, use `@Node` for the graph domain, and put `@NoRepositoryBean` on intermediate generic interfaces. Separate Neo4j and JPA repository packages to prevent overlapping scans. Finally, verify the repository proxy exists in the ApplicationContext and use the condition report to separate auto-configuration issues from runtime connection or query failures.
