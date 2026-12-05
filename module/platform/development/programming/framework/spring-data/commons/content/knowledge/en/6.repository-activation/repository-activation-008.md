# Verifying Repository Beans Are Registered with the Right Store

Being able to inject a repository is not enough to conclude that it was registered with the right store. You need to know which interface was registered, which module's factory created it, whether the domain type and ID type match, and finally verify the storage resource the bean actually uses.

In the `SPRING_DATA_COMMONS` module, abstractions such as `Repository` and `CrudRepository` are shared across multiple technologies. This shared nature makes verifying module binding essential, especially when an application uses JPA, MongoDB, or multiple data sources together.

This lesson belongs to the **Repository Activation** chapter and aims for four outcomes:

- Confirm a bean of the exact repository interface exists in the expected quantity.
- Inspect the factory and metadata to verify which module created the repository.
- Check store-specific resource configuration.
- Perform a well-grounded read operation to confirm the actual access path.

## 1. Levels of Evidence to Distinguish

| Verification level | Evidence obtained | Limitations |
| --- | --- | --- |
| Bean definition or bean name exists | The container knows of a matching registration | Does not prove the bean initializes cleanly or belongs to the intended module |
| Bean retrieved by interface | An object satisfies the Java contract exists | The object could be a mock, adapter, or manually declared bean |
| Factory and metadata match | The expected module's repository infrastructure created the bean | Does not distinguish between multiple databases of the same type |
| Resource and read operation succeed | The bean reads data from the intended resource in the test environment | Does not test every query or all deployment environments |

An application starting up successfully only proves the conditions checked during that startup lifecycle. Lazy initialization or bootstrap modes can cause certain errors to surface only when the repository is used.

Conversely, an error appearing when retrieving a bean is not necessarily caused by choosing the wrong store; it can stem from mappings, resources, or queries prepared at initialization. Read the root cause.

## 2. How Does Spring Data Choose a Module for a Repository?

When multiple repository factories are on the classpath, Spring Data uses strict repository configuration to distinguish candidates based on repository and domain information.

Important signals include:

- Module-specific interfaces, such as `JpaRepository` or `MongoRepository`.
- Module-specific domain detection annotations, such as `@Entity` or `@Document`.
- Package scopes that each repository configuration is allowed to scan.

An interface extending only `CrudRepository<Customer, Long>` provides a shared contract. When multiple modules are present, that generic contract alone may not clearly state which technology the repository belongs to. [Spring Data Commons — Using Repositories with Multiple Spring Data Modules](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html#repositories.multiple-modules)

### 2.1. Interface Names Do Not Determine the Store

Naming an interface `CustomerJpaRepository` helps humans read the code, but does not replace contracts or configuration. An interface with “Jpa” in its name can still be scanned under the wrong scope or shadowed by a manually declared bean of the same role.

Similarly, a bean name like `customerRepository` does not carry complete proof of the module or data source.

### 2.2. Domains with Multiple Annotations Need Clear Review

A class carrying both a JPA entity annotation and a document annotation from another module can create overlapping detection signals. Do not assume strict mode automatically infers the application's business intent.

Separating models or bounding scans explicitly makes configuration easier to verify. If an application intentionally shares a model, clarify module binding and verify it against that design.

### 2.3. Commons Does Not Pick a Database for You

`Repository<T, ID>` carries domain type and identifier information. It does not select a datasource, MongoDB database, schema, or connection factory on its own.

Even when the module is right, the underlying resource can still be misconfigured.

## 3. Two-Store Example with Clear Detection Signals

The code uses Java 17 or higher, JPA under the `jakarta.persistence` namespace, and synchronous MongoDB repositories. Each public type resides in its own file.

Assume the application already has:

- Spring Data JPA and Spring Data MongoDB compatible with the platform in use.
- An appropriate JPA `EntityManagerFactory` and transaction manager.
- A `MongoTemplate` able to reach the test MongoDB environment.
- Spring Boot configuration or equivalent Spring configuration to create the application context.
- Integration testing dependencies if using the tests shown later.

These snippets do not create a database server or connection credentials on their own.

### 3.1. Separating Packages by Module

```text
com.example.storecheck
├── StoreCheckApplication
├── config
│   ├── JpaRepositoriesConfiguration
│   └── MongoRepositoriesConfiguration
├── jpa
│   ├── domain
│   │   └── CustomerEntity
│   └── repository
│       └── CustomerJpaRepository
└── mongo
    ├── domain
    │   └── CustomerDocument
    └── repository
        └── CustomerMongoRepository
```

Application class placed at the root package:

```java
package com.example.storecheck;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreCheckApplication {

    public static void main(String[] args) {
        SpringApplication.run(StoreCheckApplication.class, args);
    }
}
```

In a Boot application with appropriate default infrastructure, this root package puts the example's components under configuration scope. If creating `EntityManagerFactory` manually, you must also configure its managed entities; repository scanning does not fix a persistence unit missing entities.

### 3.2. JPA Domain and Repository

```java
package com.example.storecheck.jpa.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class CustomerEntity {

    @Id
    private Long id;

    private String marker;

    protected CustomerEntity() {
    }

    public CustomerEntity(Long id, String marker) {
        this.id = id;
        this.marker = marker;
    }

    public Long getId() {
        return id;
    }

    public String getMarker() {
        return marker;
    }
}
```

```java
package com.example.storecheck.jpa.repository;

import com.example.storecheck.jpa.domain.CustomerEntity;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerJpaRepository
        extends JpaRepository<CustomerEntity, Long> {
}
```

### 3.3. MongoDB Domain and Repository

```java
package com.example.storecheck.mongo.domain;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("customers")
public class CustomerDocument {

    @Id
    private String id;

    private String marker;

    public CustomerDocument() {
    }

    public CustomerDocument(String id, String marker) {
        this.id = id;
        this.marker = marker;
    }

    public String getId() {
        return id;
    }

    public String getMarker() {
        return marker;
    }
}
```

```java
package com.example.storecheck.mongo.repository;

import com.example.storecheck.mongo.domain.CustomerDocument;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerMongoRepository
        extends MongoRepository<CustomerDocument, String> {
}
```

The two models represent customer data under two different mapping systems. The type pairs to verify are:

| Repository | Domain | ID |
| --- | --- | --- |
| `CustomerJpaRepository` | `CustomerEntity` | `Long` |
| `CustomerMongoRepository` | `CustomerDocument` | `String` |

Do not pick an ID type from URL display strings or guesses from a store name. Generics must match the Java identifier of the mapped model.

## 4. Bounding Scans for Each Store

JPA configuration:

```java
package com.example.storecheck.config;

import com.example.storecheck.jpa.repository.CustomerJpaRepository;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
        basePackageClasses = CustomerJpaRepository.class)
public class JpaRepositoriesConfiguration {
}
```

MongoDB configuration:

```java
package com.example.storecheck.config;

import com.example.storecheck.mongo.repository.CustomerMongoRepository;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration(proxyBeanMethods = false)
@EnableMongoRepositories(
        basePackageClasses = CustomerMongoRepository.class)
public class MongoRepositoriesConfiguration {
}
```

`basePackageClasses` selects a package via a representative Java type. It still scans the package and related configured regions; it does not mean registering only the passed class.

Activation annotations carry module-specific options. `@EnableJpaRepositories` manages JPA repositories; `@EnableMongoRepositories` manages MongoDB repositories. [EnableJpaRepositories API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/config/EnableJpaRepositories.html), [EnableMongoRepositories API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/repository/config/EnableMongoRepositories.html)

The examples above use the module configurations' default resource names. They assume the corresponding infrastructure beans have been provided.

In a simple Boot application, auto-configuration may already register repositories correctly. Add explicit configuration only when it helps express scope or resources you need to control, and check interactions with auto-configuration rather than allowing overlapping scan scopes.

## 5. Checking Beans by Concrete Interface

In a check against `ApplicationContext`:

```java
java.util.Map<String, CustomerJpaRepository> beans =
        context.getBeansOfType(CustomerJpaRepository.class);

if (beans.size() != 1) {
    throw new IllegalStateException(
            "Expected exactly one CustomerJpaRepository, got "
                    + beans.keySet());
}

String beanName = beans.keySet().iterator().next();
CustomerJpaRepository repository = beans.get(beanName);
```

Benefits of this approach:

- No need to guess default bean names.
- Checks the candidate count for the exact interface of interest.
- Captures the actual bean name to look up the factory in the next step.

Still, interface type alone does not prove the object's origin. A mock or manually declared adapter bean can also implement `CustomerJpaRepository`.

### 5.1. Context Scope Matters Too

`getBeansOfType` inspects the corresponding factory/context; in systems with parent/child contexts, do not automatically assume the result lists every bean across all tiers.

If ancestors also need to be checked, choose an appropriate lookup method such as the helpers in `BeanFactoryUtils`. First identify which context is responsible for holding repositories in the application architecture. [ListableBeanFactory API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/beans/factory/ListableBeanFactory.html)

### 5.2. The Check May Trigger Initialization

Looking up beans by type or requesting an instance can trigger factory/repository initialization. Under lazy configuration, this may be the first moment mapping or connection errors surface.

Therefore, distinguish “name or definition present” from “instance obtained.” When the goal is to verify a repository can be created, triggering initialization is intentional.

## 6. Retrieving the Exact Factory Using the `&` Prefix

Repository proxies are typically produced by a Spring `FactoryBean`. Spring distinguishes two lookup operations:

```java
Object repository = context.getBean(beanName);

Object factory = context.getBean("&" + beanName);
```

- The regular name returns the repository product.
- The `&`-prefixed name returns the factory bean itself.

This is a Spring container mechanism, not a convention for naming another bean manually. [Spring Framework — Customizing Instantiation Logic with a FactoryBean](https://docs.spring.io/spring-framework/reference/core/beans/factory-extension.html#beans-factory-extension-factorybean)

Under standard configuration, common factories are:

| Expected module | Corresponding factory bean |
| --- | --- |
| JPA | `JpaRepositoryFactoryBean` |
| Synchronous MongoDB | `MongoRepositoryFactoryBean` |

These two factories integrate with each module's repository mechanism. [JpaRepositoryFactoryBean API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/support/JpaRepositoryFactoryBean.html), [MongoRepositoryFactoryBean API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/repository/support/MongoRepositoryFactoryBean.html)

### Do Not Infer Module from Proxy Class Name

Runtime names such as a JDK proxy or a framework-generated proxy class do not fully identify the store. Multiple modules may use similar proxy mechanisms.

`repository.getClass().getName()` is useful for observation, but should not be the primary assertion such as “name contains Jpa so it is JPA.”

If the application uses a custom factory or repository wrapper, checks must reflect that structure. Do not treat every case not using the standard factory as broken; verify alternative evidence per design.

## 7. Verifying Metadata from the Actual Factory

`RepositoryFactoryInformation` is a Commons contract supplying metadata related to the factory and repository. From it, you can retrieve `RepositoryInformation` to inspect the interface, domain type, and ID type. [RepositoryFactoryInformation API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryFactoryInformation.html)

A verification helper for tests or diagnostic tools:

```java
import java.util.Map;

import org.springframework.beans.factory.BeanFactory;
import org.springframework.context.ApplicationContext;
import org.springframework.data.repository.core.RepositoryInformation;
import org.springframework.data.repository.core.support.RepositoryFactoryInformation;

public final class RepositoryRegistrationProbe {

    private RepositoryRegistrationProbe() {
    }

    public static <R> String requireSingle(
            ApplicationContext context,
            Class<R> repositoryType,
            Class<?> expectedFactoryType,
            Class<?> expectedDomainType,
            Class<?> expectedIdType) {

        Map<String, R> beans =
                context.getBeansOfType(repositoryType);

        if (beans.size() != 1) {
            throw new IllegalStateException(
                    "Expected one bean for " + repositoryType.getName()
                            + ", got " + beans.keySet());
        }

        String beanName = beans.keySet().iterator().next();

        Object factory = context.getBean(
                BeanFactory.FACTORY_BEAN_PREFIX + beanName);

        if (!expectedFactoryType.isInstance(factory)) {
            throw new IllegalStateException(
                    "Incorrect factory for " + beanName
                            + ": " + factory.getClass().getName());
        }

        if (!(factory instanceof RepositoryFactoryInformation<?, ?> info)) {
            throw new IllegalStateException(
                    "Factory does not provide repository metadata: "
                            + beanName);
        }

        RepositoryInformation metadata =
                info.getRepositoryInformation();

        if (!metadata.getRepositoryInterface().equals(repositoryType)) {
            throw new IllegalStateException(
                    "Repository interface mismatch: " + beanName);
        }

        if (!metadata.getDomainType().equals(expectedDomainType)) {
            throw new IllegalStateException(
                    "Domain type mismatch: " + beanName);
        }

        if (!metadata.getIdType().equals(expectedIdType)) {
            throw new IllegalStateException(
                    "ID type mismatch: " + beanName);
        }

        return beanName;
    }
}
```

The helper checks the registration model using the standard factory or an appropriate subclass. It checks the exact requested leaf interface, not merely a generic base repository.

`getDomainType`, `getIdType`, and `getRepositoryInterface` belong to Commons's repository metadata. They help verify the contract used by the factory. [RepositoryMetadata API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryMetadata.html)

### 7.1. Why Use `isInstance` for the Factory?

`expectedFactoryType.isInstance(factory)` accepts subclasses of the expected factory. Strict comparison `factory.getClass() == ...` could falsely reject a valid customization.

If a custom factory does not extend the standard type, write a check tailored to that customization instead of loosening all conditions.

### 7.2. Why Not Check Persistent Entities via a Universal Assumption?

Some persistence mechanisms do not expose a `MappingContext` through this path, so persistent entity metadata from the factory may not be available.

Do not treat the absence of that metadata object as universal proof that the repository is wrong. Choose APIs and evidence levels suited to the module; the helper above focuses on interface, domain, ID, and factory.

### 7.3. Contract Metadata Does Not Check Every Mapping

ID metadata matching the repository generics still does not prove every annotation, converter, or relationship mapping is valid. Mappings and queries may require initialization or data operations to verify.

Do not replace exercising the repository with merely reflecting metadata off the interface and treating runtime registration as verified. Inspect actual objects and factories in the context.

## 8. Integration Testing Both Modules

In the sample project, place the helper in test sources and use a test profile with real infrastructure.

```java
package com.example.storecheck;

import com.example.storecheck.jpa.domain.CustomerEntity;
import com.example.storecheck.jpa.repository.CustomerJpaRepository;
import com.example.storecheck.mongo.domain.CustomerDocument;
import com.example.storecheck.mongo.repository.CustomerMongoRepository;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.data.jpa.repository.support.JpaRepositoryFactoryBean;
import org.springframework.data.mongodb.repository.support.MongoRepositoryFactoryBean;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("store-check")
class RepositoryRegistrationTest {

    @Autowired
    private ApplicationContext context;

    @Test
    void registersJpaRepositoryWithJpaFactory() {
        String beanName = RepositoryRegistrationProbe.requireSingle(
                context,
                CustomerJpaRepository.class,
                JpaRepositoryFactoryBean.class,
                CustomerEntity.class,
                Long.class);

        assertThat(context.getBean(beanName))
                .isInstanceOf(CustomerJpaRepository.class);
    }

    @Test
    void registersMongoRepositoryWithMongoFactory() {
        String beanName = RepositoryRegistrationProbe.requireSingle(
                context,
                CustomerMongoRepository.class,
                MongoRepositoryFactoryBean.class,
                CustomerDocument.class,
                String.class);

        assertThat(context.getBean(beanName))
                .isInstanceOf(CustomerMongoRepository.class);
    }
}
```

The helper from section 7 must live in the same `com.example.storecheck` package or be imported accordingly.

These tests verify bean count, factory type, and metadata for the two specific repositories. They do not yet prove the right database or schema is used when multiple resources exist for the same technology.

### 8.1. Do Not Replace Real Repositories with Mocks in This Check

The goal is to test Spring Data registration. If a test annotation or configuration replaces the repository with a mock, being able to inject the interface no longer verifies real repository creation.

A service unit test using mocks has a different purpose and can still be useful. It does not substitute for verifying factories in the context.

### 8.2. Slice Tests Have Their Own Evidence Scope

A test initializing only a JPA slice can confirm the JPA side within that context. It does not prove the full application distinguishes modules accurately when both JPA and MongoDB are present.

Choose test scope to match the question being verified. The test profile should also reflect relevant activation configurations rather than accidentally disabling an entire module that needs to be distinguished.

### 8.3. Interpreting Results Properly

If the tests above pass in a configured project, you can conclude the checked registrations match the expected factories and metadata in that context.

This is test code to apply in the sample project, not a report claiming a specific application context has already been booted in this article.

## 9. Right Module Can Still Point to the Wrong Resource of the Same Kind

Two repositories both created by JPA factories may still require two different persistence units. Likewise, two MongoDB repositories may need to use two different `MongoTemplate` instances.

For JPA, resource configuration can be specified explicitly using:

```java
@EnableJpaRepositories(
        basePackageClasses = CustomerJpaRepository.class,
        entityManagerFactoryRef = "customerEntityManagerFactory",
        transactionManagerRef = "customerTransactionManager")
```

For MongoDB:

```java
@EnableMongoRepositories(
        basePackageClasses = CustomerMongoRepository.class,
        mongoTemplateRef = "customerMongoTemplate")
```

These are alternatives to the annotations in section 4 when the application has named infrastructure beans like those above. The name strings do not create the `EntityManagerFactory`, transaction manager, or template on their own.

Verify:

| Case | What to confirm |
| --- | --- |
| Multiple JPA persistence units | Repository packages, managed entities, EMF reference, and corresponding transaction manager |
| Multiple datasources | Which datasource the EMF actually uses, which database/schema, and which profile |
| Multiple Mongo templates | Template reference, database, and collection mappings |
| Multiple profiles or test configs | Which infrastructure beans are actually active in that run |

A factory of the right type only answers the module question. It does not distinguish database A from database B on its own.

## 10. Fixture Read Check to Confirm the Access Target

A useful verification method is placing intentionally marked data inside the expected resource.

Suppose the test environment is prepared independently:

| Expected resource | Fixture |
| --- | --- |
| Target JPA database/schema | Customer ID `9001`, marker `jpa-target-A` |
| Target MongoDB database | Document ID `storecheck-customer`, marker `mongo-target-A` |

Fixtures must be inserted via a connection or client known to point at the intended resource, after schema initialization and before the verification read.

Do not seed through the very repository suspected of miswiring and then read back with that same repository to prove the target is right. Both operations could hit the same wrong resource while the test still passes.

### 10.1. JPA Read Check

In a test with the fixture present:

```java
CustomerJpaRepository repository =
        context.getBean(CustomerJpaRepository.class);

CustomerEntity marker = repository.findById(9001L)
        .orElseThrow(() -> new AssertionError(
                "Could not read JPA fixture from the expected resource"));

assertThat(marker.getMarker()).isEqualTo("jpa-target-A");
```

### 10.2. MongoDB Read Check

```java
CustomerMongoRepository repository =
        context.getBean(CustomerMongoRepository.class);

CustomerDocument marker =
        repository.findById("storecheck-customer")
                .orElseThrow(() -> new AssertionError(
                        "Could not read MongoDB fixture from the expected resource"));

assertThat(marker.getMarker()).isEqualTo("mongo-target-A");
```

Both snippets belong to separate tests. They require the fixtures to actually be prepared; the code does not create the data itself.

### 10.3. Avoid Fixtures That Cannot Distinguish Resources

If every database contains the same ID and the same marker, that read check cannot distinguish targets.

You can use distinct markers across resources or prepare fixtures exclusive to the test environment. When distinguishing two JPA databases of the same type, the marker data should catch hitting the wrong database, not merely missing connections.

If you suspect caching or a persistence context is masking real access, choose an independent read context and observe store-side activity accordingly. Do not rely solely on an object already sitting in memory as proof.

### 10.4. Scope of the Read Check

Reading a fixture proves one ID-based access path and the mappings required for it. It does not test every derived query, projection, auditing feature, or write transaction.

Additional capabilities require dedicated tests based on requirements and store support.

## 11. Using Logs and the Auto-Configuration Report to Narrow Issues

In the test project's configuration, you can enable:

```properties
logging.level.org.springframework.data.repository.config=DEBUG
debug=true
```

Repository logs show scanning, candidate detection, and registration. With Boot, debug mode provides the condition evaluation report showing which auto-configurations applied or did not apply. [Spring Boot — Auto-configuration](https://docs.spring.io/spring-boot/reference/using/auto-configuration.html)

Questions to answer from logs:

1. Which module is performing repository scanning?
2. Does package scanning cover the right interfaces?
3. Was any interface excluded because module binding could not be determined?
4. Are two configurations attempting to register the same repository or same bean name?
5. Which bean caused an auto-configuration to back off or fail conditions?

Logs reporting a count of repositories found do not prove each specific repository is bound to the right module. Verify interface names, factories, and metadata.

Log messages can change across versions. Tests should rely on APIs and behavior whenever possible rather than verbatim assertions on a log line.

## 12. Symptom-Based Diagnostic Workflow

| Symptom | What to inspect first | What not to conclude hastily |
| --- | --- | --- |
| No bean for interface | Activation, profiles, package scan, and module dependencies | Missing `@Repository` is not the usual cause |
| Multiple matching beans | Specific registrations, aliases, manual configs, and context scope | `@Primary` does not fix beans' store bindings |
| Bean present, cannot retrieve factory via `&` | Mock, adapter, or custom registration | Do not assume the object was created by a standard Spring Data factory |
| Factory belongs to unexpected module | Scanning, specialized interfaces, and domain annotations | Store name in interface name is insufficient |
| Factory matches, domain/ID mismatches | Generics, base interfaces, and looked-up bean | Do not fix using raw types or casts |
| Factory and metadata match, fixture fails | EMF/template references, database/schema, and profiles | Same factory type does not prove same resource |
| Context starts, first call fails | Lazy/bootstrap mode, mappings, queries, and connections | Successful startup does not test every execution path |
| Repository registered twice | Scan configuration and auto-configuration mechanisms | Allowing bean-name overriding can hide the root cause |

### 12.1. `@Qualifier` and `@Primary` Resolve Injection Selection

These mechanisms pick one bean among candidates. They do not change which factory created a bean or automatically switch a repository from MongoDB to JPA.

If two beans share an interface yet one is misconfigured for the wrong store, picking the other does not make the bad registration go away. Fix or clarify the entire configuration per design.

### 12.2. Do Not Fix Blindly with Annotations

Putting `@Repository` on an interface does not replace repository activation. Adding `@ComponentScan` does not automatically configure entity scanning, repository scanning, and resources.

If a generic base interface is not a concrete repository, check `@NoRepositoryBean` usage. Do not place this annotation on a leaf repository you want created just to make a registration error go away.

### 12.3. Correct Contracts Still Need Correct Resources

A test checking only generics or annotations in source code checks only declared intent. To verify runtime behavior, inspect the context, factory, and resources used.

## 13. Verification Order

```mermaid
flowchart TD
    A["Identify interface and expected store"] --> B["Check dependencies, activation, profile, and scan"]
    B --> C["Look up exact interface in context"]
    C --> D["Check expected bean count"]
    D --> E["Retrieve FactoryBean with & prefix"]
    E --> F["Verify factory and domain/ID metadata"]
    F --> G["Verify resource references"]
    G --> H["Read independent fixture from target store"]
    H --> I["Conclude within verified scope"]
```

This order ensures each conclusion is backed by evidence:

- “Bean exists” relies on context lookup.
- “Bean created by expected module” relies on the corresponding factory.
- “Bean carries right contract” relies on metadata.
- “Bean hits expected resource” relies on configuration and a target-distinguishing read.

If the system uses custom factories, proxies, or contexts, adapt evidence gathering to that structure. Do not skip these questions merely because one standard helper does not apply verbatim.

## 14. Reinforcement Exercises

### Scenario A: application has both JPA and MongoDB, yet repository uses Commons only

An interface extends `CrudRepository<Customer, Long>`, the domain lacks clear module-detection signals, and both scan scopes overlap.

**Direction:** clarify module binding with specialized interfaces, mappings, and appropriate scan scopes. Then verify the actual factory; do not rely on the repository name.

### Scenario B: repository can be injected in a test with mocks

A service test injects `CustomerJpaRepository` and passes using fake data.

**Limitation:** the test checks interaction with a mock, not that Spring Data registered a real JPA repository. A separate context and factory check is required.

### Scenario C: JPA factory is right, yet customer is read from another database

The application has two active `EntityManagerFactory` instances. Generics and factory type match, but the marker does not.

**Direction:** inspect `entityManagerFactoryRef`, transaction manager, and the datasource/schema of the persistence unit used by the repository.

### Scenario D: bean name exists, yet first retrieval fails

The repository is configured for deferred initialization. Checking the definition succeeds, yet `getBean` or the first invocation errors out.

**Explanation:** definition and instance are two different levels of evidence. Read the root cause to distinguish mapping, query, or resource failures.

### Scenario E: test writes and reads using the same repository and passes

The development team treats that as proof the repository is wired to the right resource.

**Limitation:** both operations could be hitting the exact same wrong resource. You need a fixture prepared independently on the expected target or equivalent resource-distinguishing evidence.

Verifying the right store requires connecting configuration intent with runtime objects and the actual data target. Only with solid evidence across beans, factories, metadata, and resources do you have a clear foundation to verify module-specific repository capabilities further.
