# Unable to identify store in multi-module mode

## 1. Read the store assignment message accurately

In the **Errors and diagnostics** chapter of the **SPRING_DATA_COMMONS** module, a common error appears when an application has multiple Spring Data modules, yet a repository does not clearly indicate which storage technology it belongs to.

A typical message contains the fragment:

~~~text
Could not safely identify store assignment for repository candidate ...
~~~

This message relates to a module evaluating a repository candidate. By itself, it does not mean the database lost connection, a query has invalid syntax, or every repository in the application failed to be created.

Three questions need to be answered before fixing:

1. Which module is emitting the message?
2. Which repository is being evaluated?
3. Is that repository being claimed and created as a bean by the right module?

For example, MongoDB rejecting a JPA repository may simply be a consequence of an overly broad scan scope. If JPA has already created the right bean and the application works, do not add a MongoDB annotation to the JPA entity just to make the log line disappear.

This lesson uses **Java 17, Spring Boot 3.5, Spring Data Commons/JPA 3.5, and Spring Data MongoDB 4.5** for illustration. Cross-check the corresponding APIs and configuration if the application uses a different version line.

## 2. Why does Spring Data switch to strict configuration?

When there is only one repository module in an application, associating a general repository with that module is usually straightforward.

When multiple repository factories are detected on the classpath, Spring Data switches to **strict repository configuration mode**. Each module must have a basis to identify eligible repositories.

Two common signals are:

- A type hierarchy containing a module-specific repository interface.
- A domain type carrying an annotation recognized by the module.

For example:

| Module | Module-specific interface in example | Domain annotation |
| --- | --- | --- |
| JPA | `JpaRepository` | `jakarta.persistence.Entity` |
| MongoDB | `MongoRepository` | `org.springframework.data.mongodb.core.mapping.Document` |

This mechanism and multi-module examples are described in [Using Repositories with Multiple Spring Data Modules](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/definition.html#repositories.multiple-modules).

Do not treat this as a universal algorithm that always "picks the interface first and ignores all annotations afterward." Each module evaluates candidates by its own signals; conflicting metadata can cause multiple modules to view the same candidate as eligible.

### Things that do not automatically select a store

| Signal | Why it is insufficient |
| --- | --- |
| Name `CustomerJpaRepository` | Custom names do not replace type hierarchy or configuration |
| ID is `Long` | Many stores support numeric IDs |
| ID is `String` | Not only MongoDB has string IDs |
| Interface sits in a folder named `mongo` | There must be a corresponding package scan configuration |
| Has `@Repository` | A stereotype is not a storage technology selector |
| Has a database URL in config | Connection and repository identification are two different steps |
| Method returns `Page` or projection | These are result abstractions, not module selectors |
| Annotated with `@Transactional` | Transaction metadata does not select a repository factory |

Package names matter when used as a scanning scope. They do not carry routing semantics just because of how they are named.

## 3. Ambiguous example: extending only a common abstraction

Suppose there is a domain class without storage metadata:

~~~java
public class Customer {

    private Long id;
    private String email;
}
~~~

Repository:

~~~java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {
}
~~~

`CrudRepository` belongs to Commons and is used by multiple modules. When both JPA and MongoDB participate in repository configuration, this declaration alone does not say which factory `CustomerRepository` needs.

Adding a generic base does not automatically make the information clearer:

~~~java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface ApplicationRepository<T, ID>
        extends CrudRepository<T, ID> {
}
~~~

~~~java
public interface CustomerRepository
        extends ApplicationRepository<Customer, Long> {
}
~~~

On the concrete repository, the type hierarchy still shows only the common abstraction. If the domain and configuration do not supply the needed information, the candidate can still be skipped in strict mode.

Do not fix this by randomly picking `@Entity` or `@Document`. First determine which store that data actually belongs to.

## 4. Valid domain metadata vs. conflicting metadata

### 4.1. Annotations can provide identification signals

If `Customer` is a JPA entity, use the proper JPA annotation and ensure the entity is managed by the persistence unit.

If `Customer` is a MongoDB document, use the corresponding MongoDB annotation and appropriate mapping.

Check the **full package import**, not just the short name:

~~~java
import jakarta.persistence.Entity;
import org.springframework.data.mongodb.core.mapping.Document;
~~~

An annotation with the same simple name from another library will not necessarily be recognized by the active module. In the Boot 3/JPA 3.5 example, do not take `javax.persistence.Entity` from an older platform instead of `jakarta.persistence.Entity`.

### 4.2. Do not attach both annotations just to silence the message

An example prone to conflict:

~~~java
@jakarta.persistence.Entity
@org.springframework.data.mongodb.core.mapping.Document
public class Customer {
    // ...
}
~~~

If multiple scanners see generic repositories for this domain, metadata may no longer distinguish a single module.

Sharing a single type across multiple technologies is an architectural choice requiring deliberate configuration. It should not become the default error-fixing reflex.

For most examples needing clear boundaries, separating `JpaCustomer` and `MongoCustomer`, then converting through an application model if needed, makes mapping and diagnostics easier to understand.

### 4.3. Being identified does not mean the mapping is valid

An interface extending `JpaRepository` can be recognized as a JPA candidate, yet still fail afterward because the domain does not belong to the persistence unit.

This is a different step from failing to identify the store:

~~~text
Identify repository as belonging to JPA
              |
              v
Create factory and check entity metadata
              |
              v
Possible error: domain is not yet managed by JPA
~~~

Therefore, "Not a managed type" is not fixed by ignoring store assignment and adding a qualifier at the injection point.

## 5. Distinguish stages and symptoms

A useful diagnostic flow:

~~~text
Which repository modules are on the classpath?
                  |
                  v
Which module is scanning which package?
                  |
                  v
Is the candidate recognized by that module?
                  |
                  v
Does the factory have enough metadata and resources to create a proxy?
                  |
                  v
Is the bean registered with the right name/type?
                  |
                  v
Does the application inject and invoke the right bean?
~~~

| Symptom | Stage to inspect first |
| --- | --- |
| Unable to determine store assignment | Candidate identification in the scanning module |
| No repository bean to inject | Whether the candidate was scanned, recognized, and created as a bean |
| Duplicate bean definition | Overlapping scan scopes or duplicate bean names |
| Multiple beans match dependency | Injection point and registered implementations |
| Not a managed type | JPA metadata and entity scanning scope |
| Template or datasource factory not found | Resource references of the repository factory |
| Invalid query method | Candidate has moved past identification; inspect query creation |
| Connection timeout | Backend connectivity, after separating from scanning errors |

A log message saying "candidate rejected" is not necessarily an exception that halts the application. Check the registration outcome of the right module and the exception chain, if any.

In the Commons 3.5 implementation, candidate identification logic and rejection messages can be checked in [RepositoryConfigurationExtensionSupport](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/repository/config/RepositoryConfigurationExtensionSupport.java).

If a bean is missing, look for an earlier bean creation error. An exception at the service layer may simply be the consequence of a failed repository factory.

## 6. Example of clear configuration for JPA and MongoDB

Public types are placed in separate Java files. The example uses the following package structure:

~~~text
example.multistore
    MultiStoreApplication
    config
        JpaStoreConfiguration
        MongoStoreConfiguration
    persistence.jpa
        JpaCustomer
        JpaCustomerRepository
    persistence.mongo
        MongoCustomer
        MongoCustomerRepository
~~~

The application requires JPA and MongoDB dependencies, drivers, and suitable connection settings. The repository configurations below do not create databases by themselves or replace all connection settings.

### 6.1. JPA domain and repository

~~~java
package example.multistore.persistence.jpa;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_relational")
public class JpaCustomer {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String email;

    protected JpaCustomer() {
    }

    public JpaCustomer(String email) {
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
~~~

~~~java
package example.multistore.persistence.jpa;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

public interface JpaCustomerRepository
        extends JpaRepository<JpaCustomer, Long> {

    Optional<JpaCustomer> findByEmail(String email);
}
~~~

### 6.2. MongoDB domain and repository

~~~java
package example.multistore.persistence.mongo;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("customer_documents")
public record MongoCustomer(
        @Id String id,
        String email) {
}
~~~

~~~java
package example.multistore.persistence.mongo;

import java.util.Optional;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface MongoCustomerRepository
        extends MongoRepository<MongoCustomer, String> {

    Optional<MongoCustomer> findByEmail(String email);
}
~~~

The two repositories have separate names, separate type hierarchies, and separate domain metadata. One interface is not required to extend both `JpaRepository` and `MongoRepository`.

### 6.3. Restrict repository scanning scope

~~~java
package example.multistore.config;

import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

import example.multistore.persistence.jpa.JpaCustomer;
import example.multistore.persistence.jpa.JpaCustomerRepository;

@Configuration(proxyBeanMethods = false)
@EntityScan(basePackageClasses = JpaCustomer.class)
@EnableJpaRepositories(
        basePackageClasses = JpaCustomerRepository.class)
public class JpaStoreConfiguration {
}
~~~

~~~java
package example.multistore.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

import example.multistore.persistence.mongo.MongoCustomerRepository;

@Configuration(proxyBeanMethods = false)
@EnableMongoRepositories(
        basePackageClasses = MongoCustomerRepository.class)
public class MongoStoreConfiguration {
}
~~~

`basePackageClasses` selects the package of the referenced class or interface; it does not mean scanning only that single repository. Keep package boundaries aligned with the desired scope.

`@EntityScan` targets the JPA domain part in the example. It does not replace repository scan configuration.

The scope and resource attributes of both annotations are documented in [EnableJpaRepositories](https://docs.spring.io/spring-data/jpa/docs/3.5.x/api/org/springframework/data/jpa/repository/config/EnableJpaRepositories.html) and [EnableMongoRepositories](https://docs.spring.io/spring-data/mongodb/docs/4.5.x/api/org/springframework/data/mongodb/repository/config/EnableMongoRepositories.html).

### 6.4. Root application

~~~java
package example.multistore;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MultiStoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(
                MultiStoreApplication.class,
                args);
    }
}
~~~

The root application sits above the configuration packages so component scanning detects them.

In a project that already has repository configuration, adjust the active scope. Do not pile on multiple enable annotations scanning the same region and expect strict mode to resolve duplicate registrations automatically.

## 7. Selecting a module differs from selecting a datasource within a module

Once a repository belongs to JPA, the application may still have multiple persistence units. Once a repository belongs to MongoDB, the application may still have multiple `MongoTemplate`s.

This is the next layer of configuration:

~~~text
Which module does the repository belong to?
            |
            v
Which EntityManagerFactory / MongoTemplate does that factory use?
            |
            v
Which backend does that resource connect to?
~~~

### 7.1. Multiple JPA persistence units

A configuration variant:

~~~java
@EnableJpaRepositories(
        basePackageClasses = JpaCustomerRepository.class,
        entityManagerFactoryRef = "customerEntityManagerFactory",
        transactionManagerRef = "customerTransactionManager")
~~~

The names above must point to beans that have been configured accordingly. The annotation snippet does not define those beans itself.

A wrong `entityManagerFactoryRef` can make the repository use a persistence unit that does not manage `JpaCustomer`, even when the JPA module was identified correctly.

### 7.2. Multiple MongoTemplates

The corresponding variant:

~~~java
@EnableMongoRepositories(
        basePackageClasses = MongoCustomerRepository.class,
        mongoTemplateRef = "customerMongoTemplate")
~~~

The referenced template must have the mapping, database factory, and configuration suited for this group of repositories.

Do not use a qualifier on the service as a substitute for selecting the template in repository configuration.

### 7.3. Distinguish from multiple-bean injection errors

`@Qualifier` or `@Primary` can help choose among already-existing beans for a dependency. They do not cause a repository candidate lacking metadata to be automatically recognized and created as a bean.

For example, if an application port has two valid implementations, choosing an implementation at the injection point is an application decision. If no implementation exists because the repository was excluded during scanning, adding a qualifier will not conjure up the missing implementation.

## 8. Use `@NoRepositoryBean` for its intended purpose

`@NoRepositoryBean` excludes an intermediate interface from being instantiated as a repository bean. It is useful when an interface still has unbound type variables.

See [NoRepositoryBean API](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/repository/NoRepositoryBean.html).

### 8.1. A common base is not a store selector

~~~java
@NoRepositoryBean
public interface ApplicationRepository<T, ID>
        extends CrudRepository<T, ID> {
}
~~~

The annotation prevents creating a bean for `ApplicationRepository`. Concrete repositories extending it still need enough metadata to belong to the desired module.

Do not place `@NoRepositoryBean` on a concrete repository that needs to be injected just to make the message disappear. Doing so may intentionally exclude the very bean the application needs.

### 8.2. A module-specific base keeps the signal in the hierarchy

Example of an alternative to concrete repositories extending `JpaRepository` directly:

~~~java
package example.multistore.persistence.jpa;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface JpaApplicationRepository<T, ID>
        extends JpaRepository<T, ID> {
}
~~~

A concrete repository can extend `JpaApplicationRepository<JpaCustomer, Long>`. The type hierarchy still includes a JPA-specific interface.

If you want a shared business abstraction across stores, you can separate an application port from the repository interface and write adapters for each store. You do not have to force every persistence repository through the same under-specified generic base.

### 8.3. `@RepositoryDefinition` also needs module distinction

`@RepositoryDefinition` can describe the domain and ID for an interface that does not extend `Repository` in the usual way. It is not an annotation that specifically selects JPA or MongoDB.

When using multiple modules, you still must inspect domain metadata, configuration, and how modules recognize that candidate.

## 9. Module is present but does not need repositories

An application might use JPA for business persistence and Redis solely as a cache. Having the Redis dependency does not mean every JPA repository must become a Redis repository.

If logs show a module that needs no repositories is scanning candidates belonging to another module, review the scan scope and repository enablement mechanism of that module.

With **Spring Boot 3.5**, if the application truly does not use Redis repositories, you can disable repository auto-configuration with:

~~~properties
spring.data.redis.repositories.enabled=false
~~~

This property is listed in [Spring Boot Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

It does not mean disabling all Redis capabilities or overriding every manual configuration. If the application has its own `@EnableRedisRepositories`, handle that configuration according to actual intent.

Do not apply Redis properties to other modules by guessing names. Modules may provide different properties and configuration styles.

If a module was pulled in unintentionally and is completely unused, review direct and transitive dependencies. If the module is still needed for a template or client, restrict only the repository part as needed.

### Imperative and reactive repositories must also match

Using `MongoRepository` and `ReactiveMongoRepository` are two different infrastructure choices. Enable/scanning configuration must match the repository style the application uses.

A generic reactive interface from Commons does not automatically imply every store supports that execution model. Do not fix an identification error by arbitrarily changing return types and letting an unsuitable factory handle it.

## 10. Verify after fixing using a context with all relevant modules

### 10.1. Verify metadata and beans first

After fixing, check:

- The required repository has exactly one bean of the expected type.
- The factory creating the repository belongs to the intended module.
- The JPA domain is managed by the corresponding persistence unit.
- The MongoDB repository uses the right template.
- A real query can execute against the configured backend.

Do not just observe that the old message disappeared. It might have disappeared because the repository is no longer scanned.

A slice enabling only JPA may pass without verifying the simultaneous presence of MongoDB. You need a test context representative of the actual multi-module configuration.

### 10.2. Verify factories in the default configuration example

The example below assumes the test backend is ready, the JPA schema exists, and a fixture with no matching email is used to verify an empty result.

~~~java
package example.multistore;

import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.data.jpa.repository.support.JpaRepositoryFactoryBean;
import org.springframework.data.mongodb.repository.support.MongoRepositoryFactoryBean;

import example.multistore.persistence.jpa.JpaCustomerRepository;
import example.multistore.persistence.mongo.MongoCustomerRepository;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(classes = MultiStoreApplication.class)
class StoreBindingTest {

    @Autowired
    private ApplicationContext context;

    @Test
    void repositoriesUseExpectedFactories() {
        assertThat(context.getBeanNamesForType(
                JpaCustomerRepository.class))
                .containsExactly("jpaCustomerRepository");

        assertThat(context.getBeanNamesForType(
                MongoCustomerRepository.class))
                .containsExactly("mongoCustomerRepository");

        assertThat(context.getBean(
                "&jpaCustomerRepository"))
                .isInstanceOf(
                        JpaRepositoryFactoryBean.class);

        assertThat(context.getBean(
                "&mongoCustomerRepository"))
                .isInstanceOf(
                        MongoRepositoryFactoryBean.class);
    }

    @Test
    void queryMethodsCanExecuteInConfiguredStores() {
        String missingEmail =
                "absent-for-binding-test@example.test";

        var jpaRepository = context.getBean(
                JpaCustomerRepository.class);

        var mongoRepository = context.getBean(
                MongoCustomerRepository.class);

        assertThat(jpaRepository.findByEmail(missingEmail))
                .isEmpty();

        assertThat(mongoRepository.findByEmail(missingEmail))
                .isEmpty();
    }
}
~~~

In Spring's `FactoryBean` mechanism, the normal bean name returns the product; the `&` prefix retrieves the factory itself. Under the example's default configuration, checking the factory avoids guessing from proxy class names.

Both factories are documented in [JpaRepositoryFactoryBean](https://docs.spring.io/spring-data/jpa/docs/3.5.x/api/org/springframework/data/jpa/repository/support/JpaRepositoryFactoryBean.html) and [MongoRepositoryFactoryBean](https://docs.spring.io/spring-data/mongodb/docs/4.5.x/api/org/springframework/data/mongodb/repository/support/MongoRepositoryFactoryBean.html).

If the project intentionally renames beans or uses custom factories, adjust the test to match the declared configuration. Do not treat these default names as mandatory rules for every application.

### 10.3. Interpret test results within their proper scope

Factory tests verify registration and module selection. Empty query tests verify that one query path can execute, not the entire business contract.

If a query test fails due to a missing table or unavailable backend, address that issue separately. Do not go back and alter store annotations once the factory has been proven right.

If a repository is replaced with a mock in the test context, the test no longer verifies the real persistence factory for that repository. A service test using mocks is appropriate for service logic, but does not prove store binding.

## 11. Gather just enough diagnostic evidence

You can enable focused logging for repository configuration:

~~~properties
logging.level.org.springframework.data.repository.config=DEBUG
~~~

In a Boot application, the condition evaluation report also helps inspect which repository auto-configurations are active or inactive. Combine it with manual enable configurations rather than looking at only a single source.

A useful diagnostic record includes:

| Information | Purpose |
| --- | --- |
| Repository modules actually on the runtime classpath | Explains why strict mode is active |
| Full name of the repository candidate | Avoids confusing same-named interfaces in different packages |
| Module emitting the message | Shows which module rejected the candidate |
| Type hierarchy of the repository | Finds module-specific interfaces or generic bases |
| Domain type and annotation packages | Checks actual identification signals |
| Scan scope of each configuration | Detects overlapping or missed scans |
| Bean/factory registration outcome | Verifies the right module claimed the candidate |
| First meaningful exception chain | Separates root cause from downstream injection errors |
| Referenced `EntityManagerFactory`/`MongoTemplate` | Separates module selection from resource selection |

When sharing diagnostics, bean names, types, and packages are usually more helpful than pasting full connection strings or business data into logs.

### Fixes that usually miss the root cause

| Approach | Why it may fail to solve the issue |
| --- | --- |
| Adding `@Repository` to every interface | Does not specify a storage module |
| Changing `Long` to `String` | ID type is not a store selector |
| Adding `@Primary` on the service | Does not create the missing repository |
| Putting `@NoRepositoryBean` on a concrete repository | May exclude the needed bean |
| Putting both `@Entity` and `@Document` on the domain | May create conflicting signals |
| Renaming folders while keeping old scanning | Actual scan scope did not change as intended |
| Enabling bean definition overriding | May mask duplicate registration or the wrong factory |
| Silencing logs | Only removes the observable symptom |
| Removing all modules except JPA | May drop MongoDB/cache capabilities actually needed |
| Running only a single test slice | May miss the exact multi-module scenario |

Two interfaces with the same short name in different packages can also hit bean naming conflicts under the active naming strategy. That is a bean registration error to inspect separately; renaming or configuring suitable names does not replace identifying the store.

## 12. Ordered troubleshooting workflow

1. Determine which stores and repository types the application actually needs.
2. Read the module emitting the message along with the full name of the candidate.
3. Inspect the type hierarchy, domain metadata, and annotation imports.
4. Inspect scanning scope, generic bases, and exclusion annotations.
5. Separate conflicting metadata or configure clear store boundaries.
6. Cross-check factories and their referenced resources.
7. Verify that a multi-module context creates all beans and can run a real query.

If only an unrelated module rejects a candidate already managed by the right module, the fix usually lies in scan scope or unnecessary repository enablement.

If no module claims a required repository, add signals matching the intended technology and check scan configuration. If multiple modules claim or register the same candidate, narrow boundaries and remove overlapping metadata or configuration.

Shared repository abstractions let an application work across multiple stores. When multiple modules are present, clarity in types, mappings, and configuration scopes ensures those abstractions bind to the right implementations.
