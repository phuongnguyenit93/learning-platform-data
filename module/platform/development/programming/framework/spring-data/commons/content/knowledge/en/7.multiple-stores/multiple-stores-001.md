# Strict Repository Configuration Mode with Multiple Spring Data Modules

## Lesson Objectives

An application may use Spring Data JPA for relational data and Spring Data MongoDB for documents. Both modules build on Spring Data Commons abstractions, so an interface that only extends `Repository` or `CrudRepository` does not by itself state which technology it belongs to.

When multiple relevant repository factories are detected on the classpath, Spring Data switches to **strict repository configuration mode**. The goal is to determine which repository candidates have sufficient signals to be claimed and managed by a module.

This lesson belongs to the **Multiple Stores** chapter of the SPRING_DATA_COMMONS module. After this lesson, you will be able to:

- Explain when strict mode is activated and what problem it solves.
- Recognize the role of store-specific interfaces, domain annotations, and scanning scopes.
- Distinguish module configuration from selecting a physical database.
- Design JPA and MongoDB repositories with clear boundaries.
- Read store identification messages without treating every diagnostic line as a critical error.
- Avoid expecting a shared abstraction to automatically create cross-store mappings or transactions.

## 1. The Problem That Arises When One Contract Is Used by Multiple Modules

Suppose you have the interface:

~~~java
public interface CustomerRepository
        extends CrudRepository<Customer, Long> {
}
~~~

The two pieces of information from the contract are:

- The managed domain has type `Customer`.
- The identifier is expressed as `Long`.

They do not indicate whether the repository should be implemented by JPA, MongoDB, or another module.

If there is only one matching repository module in the application, the context may be clear enough. When multiple modules participate in configuration together, each module needs to determine which candidates fall within its responsibility.

~~~mermaid
flowchart TD
    A["Application repository interface"] --> B["Shared Commons metadata"]
    B --> C["JPA repository configuration"]
    B --> D["MongoDB repository configuration"]
    C --> E{"Has matching JPA identification signals?"}
    D --> F{"Has matching MongoDB identification signals?"}
    E --> G["JPA factory and infrastructure"]
    F --> H["MongoDB factory and infrastructure"]
~~~

The diagram illustrates candidate classification. It does not mean the same CRUD call is sent simultaneously to two data stores.

Once registered, a repository is bound to the execution mechanism of the module that created it. Commons does not re-select the store on each call based on method names or ID values.

## 2. How Is Strict Mode Triggered?

This mechanism is tied to detecting multiple repository factories/modules on the classpath. It does not count repository interfaces or infer the number of databases from package names.

Situations to distinguish:

| Situation | Relation to strict mode |
| --- | --- |
| One JPA module, multiple JPA repositories. | The number of repositories alone is not a reason to switch to multi-module configuration. |
| Two DataSources using the same JPA module. | A multiple data source / persistence unit problem; not equivalent to multiple Spring Data modules. |
| JPA and MongoDB both capable of participating in repository configuration. | A typical situation requiring repository classification by module. |
| A transitive dependency brings in an additional Spring Data module. | Can leave the application with multiple factories on the classpath even when the author only intended one store. |

A common illustrative log message reads:

~~~text
Multiple Spring Data modules found, entering strict repository configuration mode
~~~

This message does not by itself prove the application is broken. A properly configured multi-store application can still start up and operate normally in that mode.

It is also not a security mode, a transaction isolation level, or an input validation rule. It serves repository identification and registration.

There is no need to add a guessed property name to enable the mode. Resolve the clarity of your repository configuration rather than trying to evade the message.

## 3. Two Important Groups of Identification Signals

### 3.1. Repository Extending a Module-Specific Interface

For example:

~~~java
public interface CustomerAccountRepository
        extends JpaRepository<CustomerAccount, Long> {
}
~~~

`JpaRepository` is a signal associated with the Spring Data JPA module.

Similarly:

~~~java
public interface CustomerProfileRepository
        extends MongoRepository<CustomerProfile, String> {
}
~~~

`MongoRepository` is a signal associated with the Spring Data MongoDB module.

The infrastructure examines the repository's interface hierarchy, not just the name of the interface itself. A specialized base interface can propagate this signal to interfaces that extend it.

Naming an interface `CustomerJpaRepository` while only extending a generic contract does not create a JPA signal. Java names help human readers; type relationships and metadata are the relevant technical information.

### 3.2. Domain Annotated for Module Recognition

A module can identify a repository based on the domain type and its specific mapping annotations.

For example:

| Domain mapping | Module with associated signal |
| --- | --- |
| `jakarta.persistence.Entity` | Spring Data JPA in a JPA stack using Jakarta Persistence. |
| `org.springframework.data.mongodb.core.mapping.Document` | Spring Data MongoDB. |

Therefore, a repository extending only `CrudRepository` can still be clearly identified if the domain carries a store-specific mapping and there are no conflicting signals.

~~~java
@Entity
class CustomerAccount {
    // JPA mapping for the domain.
}

interface CustomerAccountRepository
        extends CrudRepository<CustomerAccount, Long> {
}
~~~

The snippet above only illustrates the identification relationship; a complete JPA entity still requires a valid identifier and mapping.

### 3.3. Having an Identification Signal Is Not Enough for Successful Data Access

If a repository extends `JpaRepository` but the domain is not a managed JPA type, having a signal in the interface hierarchy does not automatically make the mapping valid.

You must distinguish between:

1. Whether the candidate can be identified by a module.
2. Whether the factory can create the repository with valid metadata and mapping.
3. Whether the repository can connect to and execute operations against the actual data source.

Errors can occur at each distinct step. Do not treat successful identification as proof that the entire infrastructure is ready.

## 4. Analysis Table of Declaration Patterns

| Interface hierarchy | Domain | Assessment |
| --- | --- | --- |
| JpaRepository | Only has matching JPA mapping. | Consistent signal for the JPA module. |
| MongoRepository | Only has matching MongoDB mapping. | Consistent signal for the MongoDB module. |
| CrudRepository | Domain has matching @Entity. | Can be identified as JPA via the domain. |
| CrudRepository | Domain has matching @Document. | Can be identified as MongoDB via the domain. |
| Repository or CrudRepository | Domain has no signals recognized by any module. | Lacks a safe basis for classification under strict configuration. |
| CrudRepository | Domain carries both @Entity and @Document. | Signals multiple modules, easily causing ambiguity. |
| @RepositoryDefinition | Domain has clear signals for one module. | The annotation supplies domain/ID metadata; the module still must be identified through appropriate signals. |

Do not read this table as an absolute precedence rule stating "if a specialized interface exists, all other signals are ignored."

If the domain simultaneously provides signals for another module, that module may still consider the domain a basis for identification. Your design should keep signals consistent rather than creating a multi-mapped domain and relying on guesses about processing order.

`@RepositoryDefinition` also has no attribute to choose JPA, MongoDB, or a specific datasource. It changes how domain/ID metadata is supplied, not how store classification is solved.

## 5. The Complementary Role of Scanning Scope

Each repository configuration should scan only the area containing the repositories it manages.

For example:

~~~text
com.example.multistore
    account
        domain
        repository
    profile
        document
        repository
~~~

You can configure JPA to scan `account.repository` and MongoDB to scan `profile.repository`.

This brings two benefits:

- Reduces irrelevant candidates that a module has to inspect.
- Makes repository ownership boundaries explicit in the application configuration.

However, a package containing the word `jpa` or `mongo` does not automatically become store metadata. Scanning scope limits where candidates are searched; it does not turn a generic interface and an unmapped domain into a valid repository for every module.

Therefore, you should combine:

~~~text
Clear scanning scope
    + matching interface hierarchy or mapping signals
    + module infrastructure
        -> repository registered for its intended purpose
~~~

Do not treat package separation as a way to disable the identification requirements of strict mode.

## 6. Example of JPA and MongoDB Configuration with Clear Boundaries

This example models two pieces of data:

- Customer account in a relational data store.
- Customer preference profile in MongoDB.

The two domains share a business value `customerNumber` but have separate mappings and storage identifiers.

### 6.1. Required Dependencies and Infrastructure

In a Boot application, two starters commonly used for this example are:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-mongodb</artifactId>
</dependency>
~~~

This snippet assumes the project has an appropriate dependency management mechanism. The application also needs a relational driver, datasource, JPA infrastructure, and corresponding MongoDB connection configuration.

Do not pin a separate Commons version solely to suppress the multi-module detection message. Modules sharing Commons require a compatible set of dependencies.

The code snippets below focus on the domains, repositories, and scanning scopes. They assume connection infrastructure is already configured; the scanning configuration class does not itself provide the databases.

### 6.2. Package Structure

~~~text
com.example.multistore
    MultiStoreApplication
    config
        StoreRepositoryConfiguration
    account
        domain
            CustomerAccount
        repository
            CustomerAccountRepository
    profile
        document
            CustomerProfile
        repository
            CustomerProfileRepository
~~~

Each public class or public interface is placed in a file with the same name.

### 6.3. Relational Domain

File `account/domain/CustomerAccount.java`:

~~~java
package com.example.multistore.account.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_account")
public class CustomerAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String customerNumber;

    private String displayName;

    protected CustomerAccount() {
    }

    public CustomerAccount(
            String customerNumber,
            String displayName) {
        this.customerNumber = customerNumber;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getCustomerNumber() {
        return customerNumber;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

`@Entity` and `@Id` are imported from JPA. This domain carries no MongoDB annotations.

The ID generation strategy must match the actual relational database. The `Long` ID type alone is not enough to infer the store; the mapping and repository hierarchy make the intent clear.

### 6.4. Document Domain

File `profile/document/CustomerProfile.java`:

~~~java
package com.example.multistore.profile.document;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customer_profiles")
public class CustomerProfile {

    @Id
    private String id;

    private String customerNumber;

    private String preferredLanguage;

    protected CustomerProfile() {
    }

    public CustomerProfile(
            String customerNumber,
            String preferredLanguage) {
        this.customerNumber = customerNumber;
        this.preferredLanguage = preferredLanguage;
    }

    public String getId() {
        return id;
    }

    public String getCustomerNumber() {
        return customerNumber;
    }

    public String getPreferredLanguage() {
        return preferredLanguage;
    }
}
~~~

`@Document` indicates MongoDB mapping. `@Id` here comes from Spring Data, unlike the JPA import used in the account class.

The two domains do not need the same storage ID type. If the application relates data via customerNumber, rules such as uniqueness, synchronization, and the lifecycle of this value must be designed separately.

### 6.5. Two Specialized Repositories

File `account/repository/CustomerAccountRepository.java`:

~~~java
package com.example.multistore.account.repository;

import com.example.multistore.account.domain.CustomerAccount;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerAccountRepository
        extends JpaRepository<CustomerAccount, Long> {
}
~~~

File `profile/repository/CustomerProfileRepository.java`:

~~~java
package com.example.multistore.profile.repository;

import com.example.multistore.profile.document.CustomerProfile;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerProfileRepository
        extends MongoRepository<CustomerProfile, String> {
}
~~~

Consistent signals:

| Repository | Specialized interface | Domain mapping | ID |
| --- | --- | --- | --- |
| CustomerAccountRepository | JpaRepository | @Entity | Long |
| CustomerProfileRepository | MongoRepository | @Document | String |

There is no need to add the `@Repository` stereotype on these two interfaces just to create implementations. Each module's repository mechanism is responsible for creating the bean.

### 6.6. Package-Based Repository Scanning Configuration

File `config/StoreRepositoryConfiguration.java`:

~~~java
package com.example.multistore.config;

import com.example.multistore.account.repository.CustomerAccountRepository;
import com.example.multistore.profile.repository.CustomerProfileRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration
@EnableJpaRepositories(
    basePackageClasses = CustomerAccountRepository.class
)
@EnableMongoRepositories(
    basePackageClasses = CustomerProfileRepository.class
)
public class StoreRepositoryConfiguration {
}
~~~

`basePackageClasses` uses the package of the passed interface as the scanning anchor. It does not mean only that single interface is registered.

The application class resides in the parent package:

~~~java
package com.example.multistore;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MultiStoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(MultiStoreApplication.class, args);
    }
}
~~~

With this layout, the configuration class in the subpackage can be discovered by component scanning, while the JPA domain is in the default application scope. If the domain is moved outside the default scope, you must configure entity scanning or the persistence unit accordingly.

This example uses explicit repository configuration to illustrate the boundaries. In a Boot application where default configuration is already clear enough, adding both Enable annotations in this way is not always necessary.

## 7. Is a Shared Base Interface Enough to Identify a Store?

A base interface can reuse CRUD signatures:

~~~java
import java.util.Optional;
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface LookupRepository<T, ID>
        extends Repository<T, ID> {

    Optional<T> findById(ID id);
}
~~~

`@NoRepositoryBean` prevents creating a standalone repository bean for this base interface. It does not mark the interface as JPA or MongoDB.

A concrete interface:

~~~java
public interface CustomerLookupRepository
        extends LookupRepository<CustomerAccount, Long> {
}
~~~

still requires matching signals on the domain or in a specialized interface hierarchy. In this example, CustomerAccount has @Entity, which is the relevant JPA identification information.

If you replace the domain with a Java type that has no mapping recognized by a module, adding `@NoRepositoryBean` to the base interface does not resolve the missing information on the concrete repository.

If the application needs store-specific base repositories, you can design separate JPA and MongoDB base interfaces. Sharing abstractions at the business level can also be done through an application interface with separate adapters, rather than forcing one persistence repository to serve every role.

## 8. Why Does a Domain with Both @Entity and @Document Cause Ambiguity?

A common idea is to use the same class for both a table and a document by applying both annotations.

When a generic repository manages that class, multiple modules can see matching identification signals. The resulting store assignment for the repository is then no longer clear relative to the original intent.

Even when a repository extends a specialized interface, the domain can still provide signals to another module if the scanning scope allows that module to evaluate the candidate.

Issues to distinguish include:

- A repository being evaluated by an unintended module.
- Multiple configurations attempting to register the same candidate.
- ID mappings and data structures having different requirements.
- Entities and documents having different lifecycles or update strategies.

A clearer design direction is to use two separate persistence types, such as CustomerAccount and CustomerProfile, and convert or relate them using an intentional business value.

There is no rule saying an application can never use one class with multiple mappings. However, if you choose that approach, the application must clarify repository registration and mapping constraints rather than assuming Commons will automatically pick the right store.

## 9. Reading Messages and Determining What Actually Failed

### 9.1. Entering Strict Mode Is Not a Startup Error

The log line reporting multiple modules indicates that the mechanism is being cautious when classifying candidates. It is configuration information, not a conclusion that a dependency must be removed.

A module may log a message such as:

~~~text
Could not safely identify store assignment ...
~~~

That information must be read alongside the specific module name and repository candidate.

For example, the JPA module not claiming a Mongo repository may not be a problem if MongoDB manages that repository properly and the application has the expected beans.

### 9.2. If a Repository Is Truly Skipped, Errors May Appear Later

If no module claims a required candidate, the interface may not be registered. When a service needs to inject it, the application then reports a missing bean.

A logical analysis sequence:

~~~text
Was the candidate discovered?
    -> which modules inspected the candidate?
    -> what identification signals were present?
    -> which module actually registered it?
    -> was the bean created successfully?
    -> can data operations execute?
~~~

Do not just look at the final missing-bean line and add @Repository to the interface. Find the root cause at the earlier scanning or classification step.

### 9.3. Distinguishing Classification Errors from Infrastructure Errors

| Symptom | Cause group to check |
| --- | --- |
| Candidate is not assigned to any module. | Generic interface, unrecognized mapping, or unclear configuration scope. |
| JPA claims the repository but the domain is not managed. | Entity scanning, mapping, or persistence unit. |
| Mongo repository is created but cannot reach the server. | MongoDB connection, configuration, permissions, or infrastructure. |
| Invalid query method. | Property name, signature, or query capabilities of the module. |
| Two repository beans collide on name. | Duplicate bean names or registration configuration, not equivalent to a store identification error. |
| NoSuchMethodError in factory or metadata. | Dependency set may be incompatible. |

Strict mode only handles one part of the overall process. Do not blame connection errors or invalid derived queries on "having multiple stores" when the candidate has already been registered properly.

## 10. What Strict Mode Does Not Decide

### 10.1. Does Not Select a Physical Database for All Repositories of the Same Module

An application with two relational databases still uses the same JPA module. The JpaRepository signal only identifies the module; it does not specify which entity manager or transaction manager must be used.

That problem requires configuring the corresponding repository sets, persistence units, and infrastructure beans.

Similarly, recognizing MongoRepository does not automatically pick a MongoTemplate or a particular database in a multi-source MongoDB setup.

### 10.2. Does Not Create Atomic Cross-Store Transactions

A service calling a JPA repository and then a Mongo repository does not automatically guarantee that both commit or roll back together.

Adding `@Transactional` must be understood in terms of the transaction manager and actual capabilities. A JPA transaction manager does not automatically make a MongoDB update part of the same transaction.

If a business operation spans multiple stores, you must design data consistency, recovery, or coordinated updates as needed. That is an additional concern, not a feature of strict repository configuration.

### 10.3. Does Not Make APIs and Queries Identical

Modules share types such as Pageable, Sort, projections, or repository metadata. However, supported query sets, mappings, pagination costs, and auditing still differ.

Having the same method name does not mean you can move a repository as-is to any store without re-checking execution capabilities.

### 10.4. Does Not Synchronize Data Between Entities and Documents

Having customerNumber on both domains does not automatically create cross-store joins or a mechanism to update the profile when the account changes.

The application must decide where the source of truth lives, how synchronization works, and how to handle cases where an update succeeds on only one side.

## 11. Common Design Mistakes

| Practice | Why it does not properly solve the problem | Corrective direction |
| --- | --- | --- |
| Only renaming the interface to include Jpa or Mongo. | Names do not change type relationships or mappings. | Declare clear module signals and appropriate mappings. |
| Having every repository extend CrudRepository with unannotated domains. | Lacks a classification basis in strict mode. | Choose specialized interfaces or clear domain mappings for the module. |
| Separating folders while scanning all repositories from both modules. | Directory boundaries on disk are not reflected in configuration. | Narrow scanning scopes and keep metadata consistent. |
| Putting multiple store annotations on the same domain to "use it everywhere." | Can provide signals to multiple modules. | Evaluate separating persistence models or configuring explicit boundaries. |
| Adding @NoRepositoryBean to fix every multi-store error. | The annotation only excludes a base interface from bean creation. | Classify concrete repositories properly and verify mappings. |
| Enabling bean overriding to ignore two colliding repository names. | Can mask one bean unintentionally replacing another. | Define clear owning configurations and bean names. |
| Disabling an auto-configuration and assuming no multiple factories remain on the classpath. | Disabling one registration path does not remove dependencies or other discovery mechanisms. | Inspect dependencies, active configurations, and remaining participating registrars. |
| Changing Commons to another version to dodge the message. | Does not fix ambiguous metadata and can skew the Spring Data BOM. | Resolve module boundaries and keep dependencies compatible. |

Two repositories in different packages with the same short name can cause bean name collisions depending on the naming strategy used. Distinct names like CustomerAccountRepository and CustomerProfileRepository express intent and reduce confusion, though they do not replace module configuration.

## 12. Verification Workflow for a Multi-Store Application

A workflow you can apply when configuring or investigating:

1. List the Spring Data modules actually present on the classpath, including transitive dependencies.
2. Determine which module each repository should belong to.
3. Verify that the interface hierarchy and domain mapping are consistent with that intent.
4. Define the scanning scope for each repository configuration.
5. Verify that the domain is managed by the module's infrastructure.
6. Verify that the required repository beans are created and injected with the right types.
7. Execute a suitable data operation on each repository in a working environment.
8. Separately evaluate cross-store requirements such as transactions and synchronization.

Verification table for the example:

| Item to verify | Account | Profile |
| --- | --- | --- |
| Expected module | JPA | MongoDB |
| Specific interface | JpaRepository | MongoRepository |
| Domain mapping | @Entity | @Document |
| Repository scope | account.repository | profile.repository |
| Required infrastructure | Appropriate persistence unit and datasource. | Appropriate MongoDB infrastructure. |
| ID type | Long | String |

Each verification level has its own meaning. Successfully injecting a bean proves registration/injection, while a successful real operation provides additional evidence about connectivity and execution along the data path in use.

## 13. Practice Exercises

### Exercise 1: Classifying Four Candidates

An application has the JPA and MongoDB modules. Analyze:

1. A repository extending JpaRepository whose domain only has @Entity.
2. A repository extending CrudRepository whose domain only has @Document.
3. A repository extending CrudRepository whose domain has no module signals.
4. A repository extending CrudRepository whose domain carries both @Entity and @Document.

For each case, explain which signals enable classification or what makes the configuration unclear. Do not rely solely on interface names.

### Exercise 2: Separating Scanning Scopes

An application currently has both JPA and MongoDB configurations scanning a parent package containing all repositories.

Propose a package layout and two separate scanning scopes. Explain why, even after separating packages, domains and interface hierarchies still need appropriate mappings or module signals.

### Exercise 3: Distinguishing Module and Data Source

A repository is definitively JPA, but the application has two entity manager factories.

Explain why strict repository configuration has not finished selecting the physical database for that repository. State the configuration links that must be clarified next.

### Exercise 4: Reading Messages in Context

Logs indicate that the JPA module could not safely assign a candidate that has a MongoDB domain. Afterward, MongoDB registers the candidate and the service injects it successfully.

Identify which information is normal diagnostic output and what evidence is still needed before concluding that data operations work.

A clear multi-store configuration maintains three boundaries: which module a repository belongs to, which infrastructure that module uses, and how business logic coordinates data. Strict repository configuration supports the first boundary; the remaining two must be designed and configured according to the actual capabilities of each data store.