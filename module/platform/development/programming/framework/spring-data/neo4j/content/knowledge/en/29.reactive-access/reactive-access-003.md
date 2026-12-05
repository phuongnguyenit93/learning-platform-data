# Configuring AbstractReactiveNeo4jConfig and @EnableReactiveNeo4jRepositories

Spring Data Neo4j (SDN) provides two data access models: imperative and reactive. In the reactive model, repositories return `Mono<T>` or `Flux<T>`, the client and template also emit Reactor publishers, and transactions are managed by `ReactiveNeo4jTransactionManager`. For these components to work together, the application must properly configure the Neo4j Driver, mapping context, reactive client, reactive template, and repository scanning mechanism.

When not using Spring Boot, the `AbstractReactiveNeo4jConfig` class consolidates most of the foundational setup into a single Java configuration class. The `@EnableReactiveNeo4jRepositories` annotation activates detection and creation of reactive repositories. The two components serve distinct roles: the configuration class provides the Neo4j access infrastructure, while the annotation specifies where to find repositories and which infrastructure beans those repositories will use.

## 1. Components in a Reactive Configuration

An SDN reactive configuration typically includes the following components:

| Component | Role |
|---|---|
| `Driver` | Connects to Neo4j over Bolt; serves as input for the client and transaction manager |
| `ReactiveNeo4jClient` | Executes Cypher using the reactive API and participates in Spring reactive transactions |
| `Neo4jMappingContext` | Manages metadata for entities, nodes, relationships, and mapped properties |
| `Neo4jConversions` | Provides conversion rules between Java types and Neo4j types |
| `ReactiveNeo4jTemplate` | Lower-level reactive API than repositories for reading, writing, and mapping entities |
| `ReactiveNeo4jTransactionManager` | Bridges Spring's transaction context with Neo4j Driver transactions |
| `@EnableReactiveNeo4jRepositories` | Scans packages and creates proxies for reactive repository interfaces |

`AbstractReactiveNeo4jConfig` supplies the core infrastructure beans. Subclasses must provide the `Driver` by overriding `driver()`. The `ReactiveNeo4jClient`, `ReactiveNeo4jTemplate`, `Neo4jMappingContext`, and reactive transaction manager beans are built on top of the Driver and related settings.

There is no separate `ReactiveDriver` type to create for SDN. The configuration still returns `org.neo4j.driver.Driver`; the reactive client uses the Neo4j Java Driver's reactive API underneath.

## 2. When to Use AbstractReactiveNeo4jConfig?

`AbstractReactiveNeo4jConfig` is a Java configuration class for Spring applications using reactive SDN, especially when not using Spring Boot auto-configuration. This API has been available since Spring Data Neo4j 6.0 and avoids manually creating and wiring every SDN bean.

The configuration class exposes key extension points:

- `driver()`: required override returning the Neo4j Java Driver.
- `getMappingBasePackages()`: selects packages containing mapped entities; defaults to the package of the concrete configuration class.
- `reactiveDatabaseSelectionProvider()`: selects the database; defaults to Neo4j's default database.
- `neo4jConversions()`: can be overridden if the application needs custom conversions.
- `cypherDslConfiguration()`: can be overridden when Cypher DSL configuration is needed.

Beans such as `reactiveNeo4jClient`, `reactiveNeo4jTemplate`, `neo4jMappingContext`, and `reactiveTransactionManager` are already provided. You do not need to redeclare them when using default settings.

## 3. Minimal Reactive Configuration Without Spring Boot

Suppose entities live in `com.example.catalog.domain` and repositories live in `com.example.catalog.repository`. You can define the configuration class as follows:

Entity used in the example:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    @Id
    @GeneratedValue
    private Long id;

    private String name;

    protected Person() {
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

Reactive repository:

```java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import reactor.core.publisher.Flux;

public interface PersonRepository
        extends ReactiveNeo4jRepository<Person, Long> {

    Flux<Person> findByNameContaining(String text);
}
```

```java
import java.util.Collection;
import java.util.Collections;

import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.AbstractReactiveNeo4jConfig;
import org.springframework.data.neo4j.repository.config.EnableReactiveNeo4jRepositories;
import org.springframework.transaction.annotation.EnableTransactionManagement;

import com.example.catalog.domain.Person;
import com.example.catalog.repository.PersonRepository;

@Configuration
@EnableReactiveNeo4jRepositories(
    basePackageClasses = PersonRepository.class
)
@EnableTransactionManagement
public class ReactiveNeo4jConfiguration extends AbstractReactiveNeo4jConfig {

    @Bean
    @Override
    public Driver driver() {
        return GraphDatabase.driver(
            "bolt://localhost:7687",
            AuthTokens.basic("neo4j", "replace-with-secret")
        );
    }

    @Override
    protected Collection<String> getMappingBasePackages() {
        return Collections.singletonList(
            Person.class.getPackage().getName()
        );
    }
}
```

In this example:

1. `driver()` creates the `Driver` used by SDN. This is a shared bean in the application context; do not create a new `Driver` per request.
2. `@EnableReactiveNeo4jRepositories` enables reactive repository scanning in the package of `PersonRepository`.
3. `getMappingBasePackages()` specifies the package containing entities so SDN can build mapping metadata.
4. `@EnableTransactionManagement` enables Spring's transaction annotation processing. `AbstractReactiveNeo4jConfig` provides the reactive transaction manager for Neo4j operations.

This is an illustrative configuration. In real applications, URI, username, and password should come from environment configuration or a secret manager; do not commit credentials into source code.

## 4. Distinguishing Repository Scanning and Entity Mapping Scanning

The two scanning scopes serve different purposes:

- `@EnableReactiveNeo4jRepositories` locates repository interfaces to create proxies.
- `getMappingBasePackages()` locates mapped entities such as classes annotated with `@Node`.

For example, if repositories are in `com.example.catalog.repository` and entities are in `com.example.catalog.domain`, the configuration must cover both packages using their respective mechanisms:

```text
com.example.catalog
├── domain
│   ├── Person.java          (@Node)
│   └── Movie.java           (@Node)
└── repository
    ├── PersonRepository.java
    └── MovieRepository.java
```

You can specify a common parent package for mapping if all entities reside under that package:

```java
@Override
protected Collection<String> getMappingBasePackages() {
    return Collections.singletonList("com.example.catalog.domain");
}
```

If entities live in multiple packages without a suitable common parent package, return a list of the packages to scan. Do not assume repository scanning automatically covers all entity packages.

## 5. Specifying Packages for @EnableReactiveNeo4jRepositories

`@EnableReactiveNeo4jRepositories` has been available since Spring Data Neo4j 6.0 and supports several ways to select packages:

### basePackages

```java
@EnableReactiveNeo4jRepositories(
    basePackages = {
        "com.example.catalog.repository",
        "com.example.identity.repository"
    }
)
```

This declares packages as strings. When refactoring or renaming packages, strings are not checked by the compiler, so take care to keep them updated.

### basePackageClasses

```java
@EnableReactiveNeo4jRepositories(
    basePackageClasses = {
        PersonRepository.class,
        AccountRepository.class
    }
)
```

This is the type-safe approach. Spring scans the package containing each specified class. You can use a dedicated marker interface or empty class to mark a package if you do not want to couple to a specific repository.

### Omitting package declarations

```java
@EnableReactiveNeo4jRepositories
```

If `value`, `basePackages`, and `basePackageClasses` are all omitted, Spring scans the package of the annotated configuration class. This is convenient when repository interfaces live in the same package or subpackages of the configuration class.

`value` is an alias for `basePackages`. Choose either `value` or `basePackages`, or use `basePackageClasses` when you want Java-type package specification.

## 6. Key Attributes of @EnableReactiveNeo4jRepositories

In addition to package scanning, the annotation lets you specify the beans that generated repositories will use:

| Attribute | Default | Meaning |
|---|---|---|
| `neo4jTemplateRef` | `reactiveNeo4jTemplate` | Bean name of `ReactiveNeo4jTemplate` |
| `neo4jMappingContextRef` | `neo4jMappingContext` | Bean name of `Neo4jMappingContext` |
| `transactionManagerRef` | `reactiveTransactionManager` | Bean name of the reactive transaction manager |
| `repositoryFactoryBeanClass` | `ReactiveNeo4jRepositoryFactoryBean` | Factory that creates repository proxies |
| `repositoryBaseClass` | `DefaultRepositoryBaseClass` | Custom base class for repository proxies |
| `repositoryImplementationPostfix` | `Impl` | Postfix used to locate custom repository implementations |
| `considerNestedRepositories` | `false` | Whether to scan repository interfaces nested inside classes |
| `includeFilters`, `excludeFilters` | Empty | Filters for repository interfaces to include or exclude |
| `namedQueriesLocation` | Per SDN default | Location of the named queries file |

Normally, you do not need to change default bean references when using `AbstractReactiveNeo4jConfig`. Only configure `neo4jTemplateRef`, `neo4jMappingContextRef`, or `transactionManagerRef` when an application has multiple Neo4j setups or defines custom bean names.

Example using a custom-named transaction manager:

```java
@EnableReactiveNeo4jRepositories(
    basePackageClasses = PersonRepository.class,
    transactionManagerRef = "catalogReactiveTransactionManager"
)
```

When changing bean names, ensure the referenced bean has the corresponding reactive type. Do not point a reactive repository to an imperative `Neo4jTransactionManager`.

## 7. Reactive Database Selection

`AbstractReactiveNeo4jConfig` provides a `ReactiveDatabaseSelectionProvider`. By default, the provider lets Neo4j select the default database. If the application targets a specific database, override this bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;

@Bean
@Override
protected ReactiveDatabaseSelectionProvider reactiveDatabaseSelectionProvider() {
    return ReactiveDatabaseSelectionProvider
        .createStaticDatabaseSelectionProvider("catalog");
}
```

The reactive provider returns `Mono<DatabaseSelection>`. If you want to select a database per tenant or per request context, you can implement a provider that resolves the database selection asynchronously. Do not call `block()` to obtain the database name inside the provider.

When configuring the client and transaction manager manually, use the same `ReactiveDatabaseSelectionProvider` for both. `AbstractReactiveNeo4jConfig` already wires the provider into `ReactiveNeo4jClient` and `ReactiveNeo4jTransactionManager` this way.

The database must already be created and granted appropriate permissions. SDN only selects the database to query; it does not create new databases automatically.

## 8. Reactive Repositories Must Use the Right Interface

After enabling `@EnableReactiveNeo4jRepositories`, repository interfaces must extend `ReactiveNeo4jRepository`:

```java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import reactor.core.publisher.Flux;

public interface PersonRepository
        extends ReactiveNeo4jRepository<Person, Long> {

    Flux<Person> findByNameContaining(String text);
}
```

Reactive CRUD methods return `Mono` or `Flux`. Do not use the imperative `Neo4jRepository` if you want the repository to operate via the reactive API.

A service can continue composing on top of the publisher:

```java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class PersonService {
    private final PersonRepository repository;

    public PersonService(PersonRepository repository) {
        this.repository = repository;
    }

    public Mono<Person> findById(Long id) {
        return repository.findById(id);
    }
}
```

Do not call `.block()` or `.subscribe()` inside repositories or services just to force a reactive flow into an imperative one. Return `Mono` or `Flux` to the WebFlux controller or application-boundary component so it handles downstream processing and subscription management.

## 9. Configuring Reactive Transactions

`AbstractReactiveNeo4jConfig` provides the `reactiveTransactionManager` bean. With `@EnableTransactionManagement` enabled, service methods can use `@Transactional` with reactive return types:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class PersonRegistrationService {
    private final PersonRepository personRepository;
    private final AuditRepository auditRepository;

    public PersonRegistrationService(
            PersonRepository personRepository,
            AuditRepository auditRepository) {
        this.personRepository = personRepository;
        this.auditRepository = auditRepository;
    }

    @Transactional
    public Mono<Person> register(Person person) {
        return personRepository.save(person)
            .flatMap(saved -> auditRepository.recordCreated(saved.getId())
                .thenReturn(saved));
    }
}
```

This example assumes `AuditRepository.recordCreated(...)` also returns a reactive publisher and uses the same reactive transaction manager. Operations within the same Reactor chain can participate in the same transaction. Reactive transactions are bound to the Reactor Context rather than thread-locals like imperative transactions.

With reactive transactions, actual work executes when the publisher is subscribed to. Spring manages the transaction during the subscription of the `Mono` or `Flux` returned by the method. Therefore, a proxy-managed method must return a publisher so Spring keeps the transaction open across the entire execution.

Minimal contract for the audit component in the example:

```java
import reactor.core.publisher.Mono;

public interface AuditRepository {
    Mono<Void> recordCreated(Long personId);
}
```

Do not detach part of the work from the chain with `subscribe()` and expect it to remain inside the method's transaction. If a publisher is not chained into the returned publisher, Spring cannot ensure it finishes within the same transaction boundary.

## 10. Spring Boot or AbstractReactiveNeo4jConfig?

The two configuration approaches serve different environments:

| Environment | Configuration Approach |
|---|---|
| Plain Spring context without Boot | Extend `AbstractReactiveNeo4jConfig`, override `driver()`, and enable `@EnableReactiveNeo4jRepositories` |
| Spring Boot with `spring-boot-starter-data-neo4j` and Project Reactor | Use auto-configuration; reactive style is detected when Reactor is on the classpath and scans auto-configuration packages by default |
| Spring Boot needing custom repository packages | Use `@EnableReactiveNeo4jRepositories` with `basePackages` or `basePackageClasses` as needed |
| Spring Boot needing reactive transactions | Declare a `ReactiveNeo4jTransactionManager` bean if not present; Boot does not auto-configure a reactive transaction manager |

In Spring Boot, `Driver` is normally configured via `spring.neo4j.*` properties. When manually defining `Driver` or `AbstractReactiveNeo4jConfig`, understand that user-defined beans can replace or conflict with auto-configured beans. Do not combine the entire `AbstractReactiveNeo4jConfig` with redeclaring client/template/transaction manager beans of the same name without clear reason.

Example adding a reactive transaction manager in Spring Boot:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;

@Configuration(proxyBeanMethods = false)
public class ReactiveTransactionConfiguration {

    @Bean
    public ReactiveNeo4jTransactionManager reactiveTransactionManager(
            Driver driver,
            ReactiveDatabaseSelectionProvider databaseSelectionProvider) {
        return new ReactiveNeo4jTransactionManager(
            driver,
            databaseSelectionProvider
        );
    }
}
```

If an application only uses reactive repositories without multi-operation transactions, individual repository operations can still execute through their own mechanism. When `@Transactional` is needed to span multiple reactive operations, a corresponding reactive transaction manager must be present.

## 11. Separating Imperative and Reactive Configurations

SDN has two repository infrastructures:

- `@EnableNeo4jRepositories` creates imperative repositories, typically extending `Neo4jRepository` and returning entities or regular collections.
- `@EnableReactiveNeo4jRepositories` creates reactive repositories, typically extending `ReactiveNeo4jRepository` and returning `Mono`/`Flux`.

The two repository styles use different factories and transaction managers. If an application intentionally supports both, separate packages so each annotation scans only its intended interfaces. Avoid letting both configurations scan overlapping repository packages, as this can cause unwanted bean registration or repositories backed by the wrong infrastructure.

Example package layout:

```text
com.example.catalog
├── domain
│   └── Person.java
├── repository
│   ├── imperative
│   │   └── PersonRepository.java
│   └── reactive
│       └── ReactivePersonRepository.java
└── config
    ├── ImperativeNeo4jConfiguration.java
    └── ReactiveNeo4jConfiguration.java
```

If an application is purely reactive, there is no need to enable the imperative repository infrastructure. Avoid mixing imperative and reactive calls in the same request flow merely because both use the Neo4j Driver.

## 12. Mapping Context and Custom Conversions

`AbstractReactiveNeo4jConfig` creates `Neo4jMappingContext` based on `Neo4jConversions`. The mapping context uses the mapping base packages to discover entities and build node/relationship metadata.

If the application needs custom converters, you can override `neo4jConversions()` or register them via SDN's conversion mechanism. Ensure custom converters are used consistently by the reactive client, template, and repositories through the corresponding mapping context.

When multiple `Neo4jMappingContext` or `ReactiveNeo4jTemplate` beans exist, you can select the appropriate beans with `neo4jMappingContextRef` and `neo4jTemplateRef` in `@EnableReactiveNeo4jRepositories`. This is helpful when a single application context accesses multiple graphs or uses independent mapping configurations.

## 13. Driver Lifecycle and Connection Configuration

`Driver` is a shared infrastructure object created once in the Spring application context. Do not create a `Driver` inside each repository method or on every subscription to a `Mono`/`Flux`.

When creating a `Driver` manually:

- Use the Bolt URI appropriate for the environment, such as `bolt://localhost:7687` for local connections.
- Use `neo4j+s://` or the appropriate scheme when connecting to environments requiring TLS.
- Store username/password in secrets or environment variables.
- Configure connection pool, timeouts, and trust settings per deployment requirements.
- Let Spring manage the bean lifecycle and close the `Driver` when the application context shuts down.

When using Spring Boot, let auto-configuration create the `Driver` and configure URI/credentials in `spring.neo4j.*`. Do not create a second `Driver` unless you need separate clusters or distinct connection configurations.

## 14. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No reactive repository bean found | Missing `@EnableReactiveNeo4jRepositories` or wrong scan package | Set `basePackages`/`basePackageClasses` to the right package |
| Repository interface is not proxied | Interface extends `Neo4jRepository` instead of `ReactiveNeo4jRepository` | Use the reactive repository base interface |
| Entity mapping not found | `getMappingBasePackages()` does not cover the package with `@Node` | Add the entity package to mapping base packages |
| Cannot inject `ReactiveNeo4jTemplate` | Not using `AbstractReactiveNeo4jConfig` or missing corresponding bean | Check reactive configuration and `reactiveNeo4jTemplate` bean name |
| `@Transactional` does not start a reactive transaction | Missing `ReactiveNeo4jTransactionManager` or transaction management annotation | Configure the reactive manager and enable transaction management |
| Repository uses wrong transaction manager | `transactionManagerRef` points to imperative bean | Point it to `ReactiveNeo4jTransactionManager` |
| Queries run against default database instead of target database | `ReactiveDatabaseSelectionProvider` not configured | Override provider and share it with the reactive transaction manager |
| Multiple Driver or template beans conflict | Mixing Boot auto-configuration with inconsistent manual config | Choose one configuration approach and set explicit bean names/refs |
| Reactive flow does not execute | Publisher is not subscribed to at the application boundary | Return `Mono`/`Flux` to WebFlux or an appropriate consumer |
| Transaction finishes before operations complete | Called `subscribe()` internally or detached publisher from chain | Chain all operations into the returned publisher |
| Thread blocked in WebFlux | Called `.block()` or imperative API on the event loop | Use reactive repositories/clients/templates end-to-end |

## 15. Configuration Checklist

1. Determine whether the application uses Spring Boot or a plain Spring context.
2. If not using Boot, create a class extending `AbstractReactiveNeo4jConfig`.
3. Override `driver()` and provide a shared `Driver` bean.
4. Select entity packages via `getMappingBasePackages()`.
5. Use `@EnableReactiveNeo4jRepositories` to specify repository packages.
6. If a specific database is needed, configure `ReactiveDatabaseSelectionProvider`.
7. Use `ReactiveNeo4jRepository` for reactive repositories.
8. Ensure `ReactiveNeo4jTransactionManager` is configured if using reactive `@Transactional`.
9. Verify `ReactiveNeo4jClient`, `ReactiveNeo4jTemplate`, mapping context, and repository beans are created properly.
10. Write integration tests confirming reactive queries, mapping, and transactions work.

## 16. Self-Check

1. Which reactive SDN infrastructure beans does `AbstractReactiveNeo4jConfig` provide?
2. Why must a configuration subclass override `driver()`?
3. What is the difference between `getMappingBasePackages()` and `@EnableReactiveNeo4jRepositories(basePackages = ...)`?
4. When no package is passed to `@EnableReactiveNeo4jRepositories`, where does Spring scan?
5. Why is `basePackageClasses` usually safer than string package names?
6. What are `neo4jTemplateRef` and `transactionManagerRef` used for?
7. When should you override `reactiveDatabaseSelectionProvider()`?
8. Why must a reactive repository extend `ReactiveNeo4jRepository`?
9. Does Spring Boot automatically configure `ReactiveNeo4jTransactionManager`?
10. Why should imperative and reactive repository infrastructures not scan the same package unintentionally?

## References

- [Spring Data Neo4j — FAQ: Reactive infrastructure configuration](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — AbstractReactiveNeo4jConfig API](https://docs.spring.io/spring-data/data-neo4j/reference/api/java/org/springframework/data/neo4j/config/AbstractReactiveNeo4jConfig.html)
- [Spring Data Neo4j — EnableReactiveNeo4jRepositories API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/config/EnableReactiveNeo4jRepositories.html)
- [Spring Data Neo4j — ReactiveDatabaseSelectionProvider API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveDatabaseSelectionProvider.html)
- [Spring Boot — Working with Neo4j](https://docs.spring.io/spring-boot/reference/data/nosql.html)
