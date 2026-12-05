# Classifying Repositories by Store-Specific Base Interfaces

When an application uses multiple Spring Data modules, simply finding a repository interface is not enough to create the right bean. The infrastructure also has to determine which module is responsible for that interface: JPA, MongoDB, or another module.

One clear signal is a **store-specific base interface**. A repository extending `JpaRepository` expresses a dependency on Spring Data JPA; a repository extending `MongoRepository` expresses a dependency on Spring Data MongoDB. This signal remains meaningful even when passed through one or more intermediate base interfaces.

This lesson belongs to the **Multiple Stores** chapter and focuses on reading inheritance chains to classify repositories. It also distinguishes module selection from scanning scope, data source selection, and application-layer bean selection.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why an environment with multiple repository factories requires an explicit basis for classification.
- Identify a repository by a directly or indirectly extended store interface.
- Distinguish generic Commons base interfaces from technology-bound base interfaces.
- Use `@NoRepositoryBean` appropriately for intermediate interfaces.
- Explain why knowing a repository belongs to JPA does not yet tell you which datasource it uses.
- Recognize ambiguity caused by inheritance chains, metadata, or scanning scopes.
- Verify proper store registration and access rather than relying only on bean names or proxy names.

## 2. Why Is Classification Needed with Multiple Modules?

In an application with only one matching repository module, the infrastructure has fewer choices when handling an interface based on shared abstractions. When multiple modules' repository factories are present together, a generic interface may not carry enough information to bind to the right module.

Spring Data has a **strict repository configuration mode** when multiple repository modules are detected. This mechanism uses signals recognized by a module, such as a store-specific interface in the inheritance chain or metadata on the domain, to identify eligible candidates.

Here, "strict" refers to repository classification and configuration. It does not mean automatically raising transaction isolation, enabling authorization, or checking every query identically across all stores.

```text
Multiple repository factories on the classpath
        |
        v
Discover repository candidate
        |
        v
Modules inspect matching identification signals
        |
        +-- specific interface inheritance chain
        +-- domain metadata recognized by the module
        +-- configuration scope and related conditions
        |
        v
Register the repository using the matching module's factory
```

Specific scopes and rules must be checked against the actual module, version, and configuration. Do not imagine this as an inference engine that reads business names and picks a database automatically.

### 2.1. Multiple Modules Differ from Multiple Connection Sources

Two datasources both using JPA is a resource-selection problem within the same technology. JPA and MongoDB appearing together is a multiple-store-module problem.

Both can coexist in one application, but they must be solved at different boundaries:

| Question | Example |
| --- | --- |
| Which module does the repository belong to? | JPA or MongoDB? |
| Which infrastructure within that module does the repository use? | Sales or archive entity manager factory? |
| Which bean does the service receive? | Primary customer lookup adapter or archive data adapter? |

Extending a store-specific interface primarily supplies the basis for the first question.

## 3. Commons Interfaces Do Not Specify a Store on Their Own

Interfaces such as `Repository` or `CrudRepository` belong to the shared contract. They describe the domain, the ID, and the operation group; they do not by themselves state whether data is stored in JPA or MongoDB.

For example:

```java
import org.springframework.data.repository.CrudRepository;

public interface GenericCustomerRepository
        extends CrudRepository<CustomerData, String> {
}
```

From the inheritance chain above alone, you cannot conclude the store. `CustomerData` in this example is a type without store-specific metadata used for classification.

The following signals also do not replace a store-specific interface on their own:

- An ID of type `String`, `Long`, or another type.
- The repository having a `findByEmail` method.
- The interface name containing `Jpa`, `Mongo`, or `Document`.
- The interface having the `@Repository` annotation.
- A base interface named `PersistentRepository`.

Package names can help humans organize code and can be used to bound scanning scopes. However, a package containing the word `mongo` does not automatically turn an interface into a `MongoRepository` if configuration and mapping criteria do not match.

### 3.1. Not Every Generic Repository Fails

A repository extending only `CrudRepository` can still be identified by a module thanks to domain metadata or valid configuration. Thus, there is no rule saying "using Commons cannot run with multiple stores."

The point to remember is that **a generic inheritance chain does not provide a store-specific signal**. When no other sufficiently clear basis exists, a module may not claim that candidate; a missing-bean error may only surface when another component attempts to inject the repository.

## 4. Directly Extending a Store-Specific Interface

### 4.1. JPA Repository

```java
package example.customer.persistence.jpa;

import org.springframework.data.jpa.repository.JpaRepository;

public interface JpaCustomerRepository
        extends JpaRepository<CustomerEntity, String> {
}
```

The identification signal lies in `JpaRepository`, not the `Jpa` prefix of the interface name.

Type chain:

```text
JpaCustomerRepository
        -> JpaRepository<CustomerEntity, String>
        -> related repository abstractions
```

The JPA module can recognize this relationship. It still requires a validly mapped domain and appropriate JPA infrastructure to actually create and use the bean.

### 4.2. MongoDB Repository

```java
package example.customer.persistence.mongo;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface MongoCustomerRepository
        extends MongoRepository<CustomerDocument, String> {
}
```

Type chain:

```text
MongoCustomerRepository
        -> MongoRepository<CustomerDocument, String>
        -> related repository abstractions
```

Both examples use a `String` ID, yet belong to two different modules. This directly illustrates that the ID type is not a store classification rule.

### 4.3. Classification Does Not Mean Model Conversion

A JPA repository needs a valid JPA entity; a MongoDB repository needs an appropriate document mapping. If the domain is incompatible, identifying the interface is still not enough to create a working repository.

A store-specific interface also exposes the methods it inherits. Choosing `JpaRepository` to clarify the module simultaneously selects the corresponding JPA API surface. If callers only need a few methods, consider a narrower boundary at the usage site.

## 5. Indirect Inheritance Through a Base Interface

Applications often have a base interface to consolidate shared conventions. The store signal can be preserved through this base.

### 5.1. Base Dedicated to JPA

```java
package example.persistence.base;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface JpaBaseRepository<T, ID>
        extends JpaRepository<T, ID> {
}
```

Concrete repository:

```java
package example.customer.persistence.jpa;

import example.persistence.base.JpaBaseRepository;

public interface JpaCustomerRepository
        extends JpaBaseRepository<CustomerEntity, String> {
}
```

The inheritance chain still contains `JpaRepository`:

```text
JpaCustomerRepository
        -> JpaBaseRepository
        -> JpaRepository
```

The concrete repository does not need to repeat `JpaRepository` just for the signal to exist. The type relationship is preserved through indirect inheritance.

### 5.2. Base Dedicated to MongoDB

```java
package example.persistence.base;

import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface MongoBaseRepository<T, ID>
        extends MongoRepository<T, ID> {
}
```

Concrete repository:

```java
package example.customer.persistence.mongo;

import example.persistence.base.MongoBaseRepository;

public interface MongoCustomerRepository
        extends MongoBaseRepository<CustomerDocument, String> {
}
```

This is an alternative to direct inheritance from the previous section, not a requirement to create an additional repository with the same name in a project.

### 5.3. `@NoRepositoryBean` Is Not a Store Label

This annotation marks a base so it is not instantiated directly as a repository bean. It is useful for intermediate interfaces that are not yet bound to a concrete domain and ID.

The JPA signal of `JpaBaseRepository` comes from extending `JpaRepository`. The MongoDB signal comes from `MongoRepository`. `@NoRepositoryBean` itself carries no store-selection information.

The following example is still just a generic base:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface CommonBaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

A sub-repository of `CommonBaseRepository` does not automatically become JPA or MongoDB solely from the base's name or annotation.

### 5.4. A Store-Specific Base Still Inherits a Broad API

If `JpaBaseRepository` extends `JpaRepository`, the methods of `JpaRepository` are still present on the sub-repository. You cannot turn it into a read-only API merely by not writing write methods in the interface body.

You can keep a broad persistence base while exposing only a service or a narrow read type to consumers. Do not sacrifice contract meaning just to achieve a form of classification.

## 6. Persistence Models Must Align with Interface Signals

A JPA domain example, using the Jakarta Persistence namespace matching the chosen dependencies:

```java
package example.customer.persistence.jpa;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class CustomerEntity {
    @Id
    private String id;

    private String name;

    protected CustomerEntity() {
    }

    public CustomerEntity(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

A separate MongoDB model:

```java
package example.customer.persistence.mongo;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
public class CustomerDocument {
    @Id
    private String id;

    private String name;

    protected CustomerDocument() {
    }

    public CustomerDocument(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

The public types reside in separate files under the listed packages. The example uses application-supplied IDs; it does not describe a shared ID generation strategy across all stores.

The two models can represent the same customer concept while remaining separated to avoid mixing persistence metadata. A business result type can be constructed from them in an adapter.

Do not infer that the two repositories are interchangeable just because they share a `String` ID and the same getters. Object lifecycles, queries, constraints, and transactions still differ.

## 7. Store-Specific Interfaces, Metadata, and Scanning Scope Must Be Consistent

A store-specific interface is one basis a module uses to claim a candidate. It is not a global arbiter that automatically renders conflicting metadata harmless.

An example to avoid is a domain simultaneously annotated with JPA and MongoDB metadata while scanning scopes overlap and repositories rely on generic abstractions. Multiple modules may see signals suited to themselves, leaving repository binding unclear.

Even when adding a store-specific interface, do not assume it establishes an exclusive precedence order over every signal of another module. A safer design is to keep the signals aligned:

```text
JPA Repository
    -> inherits JPA signal
    -> JPA domain
    -> JPA configuration scope
    -> matching JPA infrastructure

MongoDB Repository
    -> inherits MongoDB signal
    -> MongoDB domain
    -> MongoDB configuration scope
    -> matching MongoDB infrastructure
```

For a model intentionally used across multiple technologies, you must explicitly verify the mapping and identification rules of the involved modules. Do not start with the assumption that every module will automatically ignore candidates unintended by the author.

## 8. Separating Scanning Scopes to Express Boundaries

A package structure might look like:

```text
example.persistence.base
    JpaBaseRepository
    MongoBaseRepository

example.customer.persistence.jpa
    CustomerEntity
    JpaCustomerRepository

example.customer.persistence.mongo
    CustomerDocument
    MongoCustomerRepository
```

Base interfaces are referenced via type relationships; they do not need to be instantiated as beans. Concrete repositories belong to each store's package.

JPA configuration:

```java
package example.configuration;

import example.customer.persistence.jpa.JpaCustomerRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
        basePackageClasses = JpaCustomerRepository.class,
        entityManagerFactoryRef = "customerEntityManagerFactory",
        transactionManagerRef = "customerTransactionManager")
public class CustomerJpaRepositoriesConfiguration {
}
```

MongoDB configuration:

```java
package example.configuration;

import example.customer.persistence.mongo.MongoCustomerRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration
@EnableMongoRepositories(
        basePackageClasses = MongoCustomerRepository.class,
        mongoTemplateRef = "customerMongoTemplate")
public class CustomerMongoRepositoriesConfiguration {
}
```

These examples assume the configurations are loaded by the context and the infrastructure beans are declared properly. They illustrate repository boundaries only, not the complete connection configuration.

`basePackageClasses` uses the type to determine the package to scan. It does not mean scanning only the single interface listed in the attribute.

### 8.1. Scanning Scope Does Not Replace Mapping

A JPA repository scanned correctly whose entity manager factory does not manage `CustomerEntity` can still produce errors. A MongoDB repository pointing to the right template whose converters or mappings are inappropriate also does not guarantee proper execution.

Module classification, scanning, and mapping are steps that must work together, not three names for the same task.

### 8.2. Auto-Configuration Must Also Be Factored Into the Design

If the application uses Spring Boot, part of the repositories may be managed by auto-configuration. When adding explicit configuration, check the coordination conditions of the modules and versions in use.

Do not re-scan an entire package just "to be sure" without knowing which source is already registering the repositories. A new module or dependency on the classpath can also change the classification context compared to before.

## 9. Situations Prone to Misclassification

### 9.1. Renaming a Generic Base to a Technology Name

```java
@NoRepositoryBean
public interface MyJpaRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

The name includes JPA, yet the inheritance chain still contains only generic abstractions. If you want to use a store-specific interface as a signal, there must be an actual matching type relationship.

Domain metadata might still assist classification in a valid configuration. What is wrong is treating the base's name as a criterion that the repository factory understands by itself.

### 9.2. Combining Two Store Interfaces into One Repository

A design to avoid:

```java
public interface UniversalCustomerRepository
        extends JpaRepository<SharedCustomer, String>,
                MongoRepository<SharedCustomer, String> {
}
```

This declaration illustrates mixing, not a recommended model. Depending on the API combination, method signature issues can also arise. Even if the type relationship compiles in some context, it does not define which module is responsible or how to unify the semantics of the two stores.

If business logic needs to access both, use two separate repositories in adapters or services with clear responsibilities.

### 9.3. Changing Annotations at the Injection Site

`@Qualifier` or `@Primary` can help pick a bean when multiple beans match a dependency. They do not turn a repository into JPA or MongoDB and do not fix a misbound factory.

Fix the classification, scope, or infrastructure references where the repository is created first. Only then resolve bean selection at the consumer layer.

### 9.4. Using `@RepositoryDefinition` as a Store Label

`@RepositoryDefinition` can describe the domain and ID for an interface in a supported declarative style. It does not specify the persistence technology on its own.

A repository declared with this annotation still needs signals and configuration so that a module can recognize, create, and execute it properly.

## 10. Quick Candidate Reading Matrix

| Inheritance chain and context | What can be concluded |
| --- | --- |
| Has `JpaRepository`, JPA domain, clear JPA scope | Has a store-specific type basis for the JPA module to recognize; still needs valid infrastructure |
| Has `MongoRepository`, document domain, clear MongoDB scope | Has a store-specific type basis for the MongoDB module to recognize; still needs valid infrastructure |
| Intermediate base extending `JpaRepository` | JPA signal is preserved through indirect inheritance |
| Only `CrudRepository`, domain without store-specific signals | Type chain is insufficient to choose a store in a multi-module context |
| Only `CrudRepository`, domain has unique metadata recognized by a module | Can be classified via metadata; not via the generic interface |
| `@NoRepositoryBean` on a generic base | The base does not create a bean directly; adds no store signal |
| Extends multiple store interfaces or has unclear overlapping metadata | Needs redesign or clarification; do not assume one store takes automatic precedence |
| Two JPA factories both scan the same JPA repository | Module is clear, but resource selection/registration may still conflict |

This matrix is a configuration-reading tool, not a substitute for module documentation or verification against a specific dependency set.

## 11. Knowing the Store Does Not Tell You the Datasource or Database

Suppose an application has two entity manager factories:

```text
salesEntityManagerFactory
archiveEntityManagerFactory
```

A repository extending `JpaRepository` indicates that it follows the JPA integration path. It does not automatically state whether it must use the sales or archive factory.

You must separate repository scopes and reference the corresponding factory/transaction manager. If the same interface is scanned by two JPA configurations, both can see the JPA signal; a store-specific interface does not resolve overlapping scans within the same module.

MongoDB has a similar situation with multiple templates or databases. The `MongoRepository` signal does not automatically choose `catalogMongoTemplate` over `archiveMongoTemplate`.

A useful relationship table:

| Repository | Module | Infrastructure bean | Business scope |
| --- | --- | --- | --- |
| Transactional customer repository | JPA | Transactional factory and transaction manager | Primary customer source |
| Profile document repository | MongoDB | Profile template | Supplementary document data |
| Archive data repository | JPA or MongoDB by design | Dedicated archive infrastructure | Archive data lookup |

These are application configuration and architecture decisions. Do not encode all of these choices in a generic name like `Repository<Customer, String>` and expect the framework to infer the business meaning.

## 12. Keeping the Business API Narrow When Persistence Is Store-Specific

Clarifying the store at the persistence layer does not force every layer of the application to depend on `JpaRepository` or `MongoRepository`.

For example, a lookup interface at the application layer might be:

```java
import java.util.Optional;

public interface CustomerLookup {
    Optional<CustomerView> findById(String id);
}
```

`CustomerView` is an application result type. The JPA adapter uses `JpaCustomerRepository`; the MongoDB adapter uses `MongoCustomerRepository`. Each adapter performs mapping and access conditions suited to its assigned role.

If two adapters both implement `CustomerLookup`, the application must decide where each adapter is used or which configuration is selected. That is a business-implementation selection problem, distinct from Spring Data classifying repositories by module.

Do not assume two adapters are equivalent solely because they implement the same interface. You must define requirements for data scope, not-found states, ID types, and change visibility.

Nor should you infer that calling two adapters in one service creates an atomic cross-store transaction. Properly classified interfaces help bind the right infrastructure; multi-resource consistency requires dedicated design.

## 13. Correct Identification Does Not Prove Every Feature Works

After a repository is bound to a module, further questions remain:

| Capability | What else must be confirmed |
| --- | --- |
| CRUD | ID mapping, new/existing state, version, and save/delete semantics |
| Derived queries | Properties, operators, and return types supported by the module |
| Pagination, sorting | Field mapping, collation, total counts, and query plans |
| Projections | Projection type, result construction, and read optimization capability |
| Query by Example | Executor and supported matching rules |
| Auditing | Configuration, time/auditor source, and write paths that actually trigger it |
| Transactions | Transaction manager, participating resources, and store limitations |

A repository identified as JPA does not automatically possess every JPA extension. A repository identified as MongoDB does not automatically support every MongoDB operator across every declaration style.

Therefore, distinguish classification errors from query-creation errors or resource-usage errors. If the right module was selected but a property name in a derived query is wrong, changing the base interface will not fix the cause.

## 14. Verification Workflow for a Repository in a Multi-Store Application

### Step 1: Write Down the Target Module Clearly

Note whether the repository uses JPA, MongoDB, or another module. If there are two sources in the same module, also note the intended factory or template.

### Step 2: Read the Entire Inheritance Chain

Trace through application base interfaces down to the actual Spring Data abstractions. Look for a store-specific interface instead of inspecting only the nearest interface name.

If only Commons interfaces are present, determine which metadata or configuration basis is being used for classification. Do not assume `@NoRepositoryBean` has chosen a store.

### Step 3: Cross-Check the Domain

Confirm that the domain is mapped for the target module. Check for overlapping metadata or annotations imported from the wrong package. For JPA, confirm that the domain is a managed type of the right factory.

### Step 4: Cross-Check Scanning and Registration Sources

Inspect the packages of enabling annotations, XML, or auto-configuration involved. Each repository group needs a clear owning configuration source.

### Step 5: Bind and Inspect Infrastructure

Confirm the factory, transaction manager, or template points to the right resource. Check not only that the bean name appears, but also its role and actual underlying data source.

### Step 6: Execute an Operation That Distinguishes the Source

Create suitable test data in each source and execute a meaningful query. If sources contain identical data, reading from the wrong source can be hard to spot.

### Step 7: Inspect the Actual Dependency Context

Runtime, tests, and IDE may have different classpaths. If an added dependency introduces another repository factory, re-check classification logs and effective configuration.

## 15. Diagnosis by Symptom

| Symptom | What to investigate |
| --- | --- |
| Log cannot safely identify the store for a candidate | Generic inheritance chain, domain metadata, and active modules |
| No repository bean available for injection | Whether the candidate was claimed, whether the base was treated as non-bean, and whether scanning and configuration were loaded |
| Duplicate name or multiple beans | Overlapping scans, multiple registration sources, or repositories sharing a simple name |
| JPA reports domain is not managed | Mapping and managed types of the bound factory |
| MongoDB creates the bean but accesses the wrong database | Referenced template and underlying database configuration |
| Adding a new store stops an old repository from being created | Multi-factory context and the old repository's classification basis |
| Bean exists but derived query fails | Property, operator, or module capabilities, not necessarily classification |

Proxies are an implementation detail. Proxy class names can change, and a bean being an instance of an interface only confirms the Java type relationship. It does not prove the bean is accessing the right database.

Similarly, logs showing several repositories discovered are useful for checking scanning, but are not enough to prove mappings, queries, and resources are all correct.

## 16. Practical Scenario

A project initially used only JPA. It had `CommonBaseRepository<T, ID> extends CrudRepository<T, ID>`, and domains were mapped for JPA. Later, the team added MongoDB and created some domains without clear metadata, while still having all repositories extend the common base.

Analyze each repository individually instead of changing everything at once:

1. Legacy JPA repositories may still be claimed via domain metadata, but actual configuration must be confirmed.
2. New repositories with the generic base and domains lacking store-specific signals may lack a classification basis.
3. The generic base does not automatically pick MongoDB just because the new repository sits in a package containing `mongo`.
4. If interface-based classification is needed, create JPA and MongoDB bases with the corresponding store-specific inheritance chains.
5. Mark intermediate bases so they are not created directly as beans.
6. Separate scanning scopes and bind the right infrastructure for each group.
7. Verify queries and store behavior after classification is clear.

If callers should not see all CRUD methods of the store-specific base, keep the repository in the persistence layer and expose an appropriate service or narrow interface. Do not mix two technologies into one base to mask a classification issue.

## 17. Self-Check Questions

### Question 1

`CustomerRepository` extends `JpaBaseRepository`, and that base extends `JpaRepository`. Does the concrete repository have a JPA signal?

**Answer hint:** Yes. The signal is preserved through indirect inheritance; there is no need to re-declare `JpaRepository` on every concrete interface.

### Question 2

Does `@NoRepositoryBean` on a base extending `CrudRepository` make sub-repositories belong to JPA?

**Answer hint:** No. The annotation prevents direct bean creation for the base. It does not select a store; you must check store-specific interfaces, metadata, and related configuration.

### Question 3

Is a repository with a `String` ID sufficient basis to conclude it is MongoDB?

**Answer hint:** No. The ID type does not identify a module. JPA can also use mapping-compatible ID types such as `String`.

### Question 4

If you already know a repository belongs to JPA, do you already know whether it uses the sales or archive datasource?

**Answer hint:** Not yet. You must inspect the configuration scope, entity manager factory, and transaction manager bound to the repository.

### Question 5

Should `JpaRepository` and `MongoRepository` be combined into one interface to build a multi-purpose repository?

**Answer hint:** No. That type relationship does not provide a shared factory or unified semantics for two stores. Use separate repositories and adapters with clear responsibilities.

### Question 6

Is a repository extending only Commons guaranteed to be rejected when multiple stores exist?

**Answer hint:** No. Domain metadata or valid configuration can help classify it. What is missing is a store signal from the generic interface chain itself.

### Question 7

Why is checking `bean instanceof JpaRepository` insufficient to confirm access to the right data source?

**Answer hint:** It confirms the type exposed by the bean, not the factory, datasource, or target database. You must verify configuration bindings and real data operations.