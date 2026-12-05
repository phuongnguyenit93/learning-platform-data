# Separating Packages to Scope Repository Scanning

When an application has only one Spring Data module, placing all repositories under the application's root package is often sufficient for an initial example. When a second store is added, the same broad package area can be evaluated by multiple configurations. As a result, a repository may not be clearly identified, may be registered unintentionally, or may be bound to an inappropriate persistence configuration.

In the **Multiple Stores** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), this lesson organizes repositories into separate package regions and constrains each scan to its proper region. The example uses **Spring Data JPA for the order write model** and **Spring Data MongoDB for the order read model**. This illustrates configuration boundaries, not a requirement that every application use two databases.

Commons provides abstractions such as Repository, CRUD, query methods, pagination, projections, and auditing. Separating packages helps determine which group of interfaces a module brings into its registration pipeline. It does not give stores identical mappings, identical query capabilities, or a shared transaction.

## 1. Why Does a Broad Root Package Become a Problem?

Suppose you start with:

```text
com.example.orders.repository
├── OrderRepository
├── OrderViewRepository
└── ExperimentalOrderRepository
```

Later the application has both JPA and MongoDB configurations, yet both scan `com.example.orders`.

```mermaid
flowchart TD
    JPA[JPA repository configuration] --> ROOT[Broad root package]
    MONGO[MongoDB repository configuration] --> ROOT
    ROOT --> A[OrderRepository]
    ROOT --> B[OrderViewRepository]
    ROOT --> C[ExperimentalOrderRepository]
```

Having two scans does not guarantee every interface becomes two beans. The infrastructure still checks repository conditions and module identification. However, a broad scope forces many interfaces outside a module's responsibility to be evaluated as candidates.

When multiple Spring Data modules are present together, repository identification can become stricter, relying on signals such as store-specific interfaces or annotations on the domain type. A repository extending only a Commons interface and using a domain type without clear store signals may not be assigned to a module as the author expects.

Separating packages clarifies things from the start:

```text
Relational write repository group -> evaluated by JPA configuration
Document read repository group -> evaluated by MongoDB configuration
Experimental group -> outside enabled scan roots
```

This is the candidate boundary, not yet the full store configuration.

## 2. Designing Packages by Feature and Storage Responsibility

A suitable structure for this example:

```text
com.example.orders
├── OrdersApplication
├── application
│   └── OrderApplicationService
├── shared
│   └── OrderStatus
├── configuration.persistence
│   ├── JpaRepositoryConfiguration
│   └── MongoRepositoryConfiguration
├── write.jpa
│   ├── model
│   │   └── PurchaseOrderEntity
│   └── repository
│       ├── JpaRepositoryPackage
│       └── OrderJpaRepository
├── read.mongo
│   ├── model
│   │   └── OrderViewDocument
│   └── repository
│       ├── MongoRepositoryPackage
│       └── OrderViewMongoRepository
└── experimental
    └── repository
        └── ExperimentalOrderRepository
```

The paths represent packages and types of the illustrative application; each public type needs a corresponding Java file when learners build the project.

You can organize by feature first and then by store, as above. Another option is `persistence.jpa` and `persistence.mongo` if that structure expresses responsibilities more clearly in the current project. What matters is not a fixed directory name, but that **each scan root has an easily explainable boundary**.

| Area | Role | Should it be a repository scan root? |
| --- | --- | --- |
| `configuration.persistence` | Holds enabling configuration classes. | Not by default, since repositories live in another branch. |
| `write.jpa.repository` | Interfaces for the JPA write path. | Yes, for the example's JPA configuration. |
| `read.mongo.repository` | Interfaces for the MongoDB read model. | Yes, for the example's MongoDB configuration. |
| `write.jpa.model` | JPA entity mappings. | This is the model area, not a substitute for the repository area. |
| `shared` | Values or contracts genuinely shared. | Do not scan broadly just because shared types exist. |
| `experimental.repository` | Experimental code not yet wired into active configuration. | Outside the two main roots unless intentionally enabled. |

Placing a repository in a `read` package does not automatically make it read-only. If the interface still exposes `save` or `delete`, those methods remain part of the contract. Operation restrictions must be expressed via proper contracts and application design, not solely via package names.

## 3. Separating Persistence Models as Well When Two Stores Have Different Roles

Clear repository packages are even more useful when each store's model also has a clear responsibility.

### 3.1. Entity for the JPA Write Path

```java
package com.example.orders.write.jpa.model;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String reference;

    protected PurchaseOrderEntity() {
    }

    public PurchaseOrderEntity(String reference) {
        if (reference == null || reference.isBlank()) {
            throw new IllegalArgumentException("Reference must not be blank");
        }
        this.reference = reference;
    }

    public Long getId() {
        return id;
    }

    public String getReference() {
        return reference;
    }
}
```

### 3.2. Document for the MongoDB Read Model

```java
package com.example.orders.read.mongo.model;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "order_views")
public class OrderViewDocument {

    @Id
    private String id;

    private Long sourceOrderId;

    private String reference;

    protected OrderViewDocument() {
    }

    public OrderViewDocument(String id, Long sourceOrderId, String reference) {
        this.id = id;
        this.sourceOrderId = sourceOrderId;
        this.reference = reference;
    }

    public String getId() {
        return id;
    }

    public Long getSourceOrderId() {
        return sourceOrderId;
    }

    public String getReference() {
        return reference;
    }
}
```

The two models have different identifiers:

- `PurchaseOrderEntity.id` is the relational entity identifier in the example.
- `OrderViewDocument.id` is the document identifier.
- `sourceOrderId` records the business link to the source order, not a relationship automatically joined across two stores by the framework.

Do not attach both `@Entity` and `@Document` to a single class just to save a few fields. A domain type carrying multiple store annotations can provide signals to multiple modules and obscure mapping boundaries. If you intentionally use one type across multiple stores, you must design and test each mapping path, module recognition, and lifecycle separately.

Value types such as status enums or interchange DTOs can be shared when their meaning is genuinely unified. Sharing value types does not mean sharing all persistence annotations and structures.

## 4. Declaring Repositories with Clear Module Signals

### 4.1. JPA Repository

```java
package com.example.orders.write.jpa.repository;

import java.util.List;
import com.example.orders.write.jpa.model.PurchaseOrderEntity;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderJpaRepository
        extends JpaRepository<PurchaseOrderEntity, Long> {

    List<PurchaseOrderEntity> findByReference(String reference);
}
```

### 4.2. MongoDB Repository

```java
package com.example.orders.read.mongo.repository;

import java.util.List;
import com.example.orders.read.mongo.model.OrderViewDocument;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderViewMongoRepository
        extends MongoRepository<OrderViewDocument, String> {

    List<OrderViewDocument> findBySourceOrderId(Long sourceOrderId);
}
```

The example uses store-specific interfaces to clarify module ownership. CRUD capabilities and many query styles remain tied to Commons abstractions, while JPA and MongoDB extensions do not become a shared guarantee across all stores.

Names like `OrderJpaRepository` or `OrderViewMongoRepository` make code easier for readers to follow and keep default bean names distinct. The framework does not pick a store solely by reading the `Jpa` or `Mongo` suffix; type relationships, metadata, and enabling configurations are the meaningful factors.

Query methods are based on properties of the corresponding model. `sourceOrderId` is a property in the document, not a request for the framework to query the JPA database first and join results into MongoDB.

### 4.3. What If You Only Want to Extend Commons Interfaces?

You can design repositories based on `CrudRepository`, `Repository`, or other Commons contracts when supported by the module. When multiple modules are present, appropriate store identification signals are still needed, such as domain annotations recognized by the module.

Do not use the reasoning "because packages are separated, any generic interface with any POJO will be picked up." Packages narrow the evaluation region; module validity and recognition requirements must still be satisfied.

| Factor | Which question does it help answer? |
| --- | --- |
| Root package | Which interfaces fall within the scan's evaluation region? |
| Store-specific module interface | Which module is this repository contract explicitly bound to? |
| Annotations on the domain type | Which store mapping/identification signals does the model provide? |
| Factory and template/client | Which persistence infrastructure does the final execution path use? |

## 5. Placing Markers Right at Repository Boundaries

Marker for JPA:

```java
package com.example.orders.write.jpa.repository;

public final class JpaRepositoryPackage {
    private JpaRepositoryPackage() {
    }
}
```

Marker for MongoDB:

```java
package com.example.orders.read.mongo.repository;

public final class MongoRepositoryPackage {
    private MongoRepositoryPackage() {
    }
}
```

A marker is an ordinary Java type. It does not need `@Repository`, `@Entity`, `@Document`, or a separate bean.

`basePackageClasses` takes the marker's package as the root. It does not select just the single marker class, nor does it walk upward to the parent package to scan an entire feature.

### 5.1. Exact Placement Matters More Than Class Name

If you move the JPA marker into:

```text
com.example.orders.write.jpa.repository.marker
```

then repositories in `com.example.orders.write.jpa.repository` itself sit above that root and are not included merely because the marker keeps the same name.

Conversely, placing both markers in `com.example.orders` gives both configurations the same broad root. Two different marker names do not produce two different scopes when their package is the same.

### 5.2. When Each Store Has Multiple Repository Groups

You can use multiple markers, placing each marker in an area owned by that module:

```java
@EnableJpaRepositories(basePackageClasses = {
    OrdersJpaPackage.class,
    BillingJpaPackage.class
})
```

That specifies the set of roots to inspect, not an intersection condition. Do not add a single marker in a broad parent package just to avoid listing roots with clear boundaries.

## 6. Enabling Two Non-Overlapping Scans

### 6.1. JPA Configuration

```java
package com.example.orders.configuration.persistence;

import com.example.orders.write.jpa.repository.JpaRepositoryPackage;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(basePackageClasses = JpaRepositoryPackage.class)
public class JpaRepositoryConfiguration {
}
```

### 6.2. MongoDB Configuration

```java
package com.example.orders.configuration.persistence;

import com.example.orders.read.mongo.repository.MongoRepositoryPackage;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration(proxyBeanMethods = false)
@EnableMongoRepositories(basePackageClasses = MongoRepositoryPackage.class)
public class MongoRepositoryConfiguration {
}
```

Both classes must actually be loaded into the context, such as being scanned as configurations under the application package or explicitly imported:

```java
@Import({
    JpaRepositoryConfiguration.class,
    MongoRepositoryConfiguration.class
})
```

These enabling snippets assume the corresponding JPA and MongoDB infrastructure is already configured. `@EnableMongoRepositories` does not install a MongoDB server; `@EnableJpaRepositories` does not pick a JDBC URL.

The scope map is now:

```mermaid
flowchart TD
    JPA[JpaRepositoryConfiguration] --> JP[write.jpa.repository]
    JP --> JR[OrderJpaRepository]
    MONGO[MongoRepositoryConfiguration] --> MP[read.mongo.repository]
    MP --> MR[OrderViewMongoRepository]
    EXP[experimental.repository] --> OFF[Outside both main scan roots]
```

### 6.3. Expectation Matrix

| Interface | Evaluated by JPA config? | Evaluated by MongoDB config? |
| --- | --- | --- |
| `OrderJpaRepository` | Yes. | Not inside MongoDB root. |
| `OrderViewMongoRepository` | Not inside JPA root. | Yes. |
| Sub-repository in `write.jpa.repository.history` | Yes, if repository and module conditions are met. | No. |
| `ExperimentalOrderRepository` in experimental branch | No. | No. |

If a repository outside the roots still has a bean, do not conclude that the package marker failed to work. Another configuration or auto-configuration path may have registered that bean.

### 6.4. Using `basePackages` When It Fits the Project

The same intent can be expressed with strings:

```java
@EnableJpaRepositories(
    basePackages = "com.example.orders.write.jpa.repository"
)
```

```java
@EnableMongoRepositories(
    basePackages = "com.example.orders.read.mongo.repository"
)
```

Package names are not `src/main/java` paths or filesystem paths. With strings, the compiler does not catch a typo in a package name the way it does when referencing a Java type. With markers, the compiler checks that the type exists, though you still need to watch whether moving a marker changes the scope.

Choose the expression your project manages cleanly. Do not mix both expecting them to intersect scopes unless you have verified the annotation's merging behavior.

## 7. Limiting Scanning Does Not Replace Persistence Configuration

### 7.1. Repository Scanning Differs from Component Scanning

Configuration classes must enter the context via component/configuration scanning or import. Once loaded, however, repository scope is governed by the respective enabling annotation.

In Boot, expanding `scanBasePackages` on `@SpringBootApplication` should not be understood as a way to automatically alter all entity and repository regions. Those mechanisms have their own rules, even though defaults are often convenient when types sit under the application package.

Adding `@Repository` to an interface also does not automatically produce a Spring Data implementation without an appropriate repository-enabling mechanism.

### 7.2. Repository Scanning Differs from Domain Type Mapping

A selected JPA repository still requires `PurchaseOrderEntity` to be in the persistence unit of the active factory. A MongoDB repository requires a mapping context capable of handling `OrderViewDocument`.

With Boot and a typical single JPA persistence unit, entities under an appropriate root package can be discovered by default. If entities live in modules or packages outside the default region, configure entity scanning or the persistence unit accordingly. `basePackageClasses` on `@EnableJpaRepositories` does not automatically become an entity scan configuration.

| Configuration layer | Example issue if missing or wrong |
| --- | --- |
| Loading configuration | Enabling annotation has not taken effect. |
| Repository scope | Target interface not found for registration, or extra interfaces inspected. |
| Module identification | Cannot determine suitable store for the repository. |
| Mapping | Domain type is unmanaged or cannot construct/persist data. |
| Connectivity | Driver, client, URL, or access credentials are unsuitable. |
| Transactions | Write path does not use the desired transaction manager or boundaries. |

Placing repositories into the right packages solves only part of this table.

### 7.3. Default Beans vs. Named Configurations

In common setups, JPA repositories use conventional infrastructure such as the entity manager factory and transaction manager; MongoDB repositories use the corresponding `MongoTemplate`. If the project has multiple choices of the same kind, specify the source for each group explicitly.

JPA example, when beans with the names below are already configured:

```java
@EnableJpaRepositories(
    basePackageClasses = JpaRepositoryPackage.class,
    entityManagerFactoryRef = "ordersEntityManagerFactory",
    transactionManagerRef = "ordersTransactionManager"
)
```

MongoDB example, when a template with the corresponding name exists:

```java
@EnableMongoRepositories(
    basePackageClasses = MongoRepositoryPackage.class,
    mongoTemplateRef = "orderViewsMongoTemplate"
)
```

These are variants replacing default configuration, not snippets to paste in without creating the referenced beans. Bean names must match actual infrastructure.

With two databases both using JPA, you still need to separate repository regions per persistence unit and configure matching factories, entities, datasources, and transaction managers. With two MongoDB databases, packages likewise do not select a database automatically; the template bound to each repository group supplies the corresponding execution path.

## 8. Where Should Shared Repository Contracts Live?

A base interface can use Commons abstractions without belonging to a single store:

```java
package com.example.orders.shared.repository;

import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseRepository<T, ID> extends CrudRepository<T, ID> {
}
```

The base interface has no concrete domain type and is not meant to create a separate repository bean. `@NoRepositoryBean` expresses that to the infrastructure.

You can place the base in a shared area outside the concrete roots. However, do not rely solely on its currently sitting outside scan roots to omit the annotation when it serves as a reusable base repository.

Concrete interfaces still must provide the domain type, ID, and appropriate module signals. When extending only a Commons base, the persistence model or module-supported mechanism must clarify store ownership. When store-specific capabilities are needed, choose a module-specific contract on the concrete repository.

### 8.1. Do Not Exclude an Entire Type Family Just to Exclude One Base

An exclude filter using `ASSIGNABLE_TYPE` for `BaseRepository` can exclude all sub-repositories as well. That is not equivalent to marking the base interface as not needing a bean.

Use packages to partition ownership, `@NoRepositoryBean` for base interfaces, and filters for genuinely needed additional selection criteria.

### 8.2. Share Only What Shares the Same Contract

Do not add a JPQL method to a shared base expecting MongoDB to execute it. Do not put a store-specific query annotation onto a shared contract just because the method name looks generic.

Types such as `Pageable`, `Sort`, projection interfaces, or `Example` can help share expressions across modules that support them. Whether a module executes those capabilities still must be verified separately. Separating packages does not make an unsupported feature available on a store.

## 9. Handling Overlapping Packages and Bean Names

### 9.1. Avoid an Old Configuration Scanning the Entire Root

After adding two narrow configurations, an old configuration might still remain, such as:

```java
@EnableJpaRepositories(basePackages = "com.example.orders")
```

This broad configuration can still pull unintended groups into evaluation. Read all active enabling sources in the real application, not just the two classes recently added.

Boot auto-configuration may back off when appropriate explicit configuration is present, depending on the release line's conditions. Therefore, seeing both Boot and `@Enable...` does not automatically prove duplicate scanning is happening. Determine which configuration path is actually registering repositories.

If two explicit configurations scan the same group, clarify ownership of that group rather than relying on load order.

### 9.2. Different Package Names Do Not Guarantee Different Bean Names

Two interfaces both named `OrderRepository` in two different packages can cause a bean name collision under the naming strategy in use.

The main example chooses `OrderJpaRepository` and `OrderViewMongoRepository` to make the distinction clear in both code and default naming. If the application uses a custom bean name generator or qualifiers, configure and test them consistently according to module capabilities.

Do not enable bean overriding just to make duplicate registration errors disappear. When one bean unintentionally replaces another, the application may start up using an unintended configuration.

### 9.3. `@Primary` Does Not Govern Scanning Scope

`@Primary` and `@Qualifier` help resolve certain dependency selection cases when injecting beans. They do not fix a repository being evaluated by the wrong module or a group configured with the wrong factory.

First register the right set of repositories and bind the right infrastructure. Only then address which bean consumers want to inject when multiple valid beans exist.

## 10. Is Splitting into Multiple Build Modules Enough?

You can place JPA and MongoDB code into two separate build modules to manage dependencies. That is helpful, yet it does not automatically create two isolated Spring contexts.

When the application brings both modules onto the same classpath, the scanner still operates across visible packages and resources in that context. A broad scan root can still include repositories from multiple JARs.

Therefore, keep both boundaries clear:

| Boundary | What it manages |
| --- | --- |
| Build modules | Dependencies, artifacts, and compilation/packaging structure. |
| Repository root packages | The set of interfaces inspected by a persistence configuration in the running context. |

Do not use file placement in two different source directories as proof that a runtime scan cannot see both.

If splitting into two truly independent applications or two contexts, re-evaluate each side's scope. That is an architectural decision different from separating packages within one application.

## 11. Testing Both Included and Excluded Repositories

### 11.1. Create an Intentionally Out-of-Scope Case

In the example's experimental area, you might have:

```java
package com.example.orders.experimental.repository;

import com.example.orders.write.jpa.model.PurchaseOrderEntity;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ExperimentalOrderRepository
        extends JpaRepository<PurchaseOrderEntity, Long> {
}
```

This interface has valid JPA shape, yet lies outside both main scan roots. It serves as a case verifying that the application does not accidentally scan too far.

### 11.2. Verify the Bean Set in Context

The test snippet below sits in an application that has already fully configured JPA, MongoDB, the packages, and the two enabling classes above. The `multiple-stores-test` profile must have an appropriate test environment and not point to data that must be preserved.

```java
package com.example.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.orders.experimental.repository.ExperimentalOrderRepository;
import com.example.orders.read.mongo.repository.OrderViewMongoRepository;
import com.example.orders.write.jpa.repository.OrderJpaRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("multiple-stores-test")
class RepositoryScopeTest {

    @Autowired
    private ApplicationContext context;

    @Test
    void exposesTheTwoExpectedGroupsWithoutTheExperimentalRepository() {
        assertThat(context.getBeansOfType(OrderJpaRepository.class))
            .hasSize(1);
        assertThat(context.getBeansOfType(OrderViewMongoRepository.class))
            .hasSize(1);
        assertThat(context.getBeansOfType(ExperimentalOrderRepository.class))
            .isEmpty();
    }
}
```

This is an example scope check in an application configuration, not a standalone test project containing every dependency and connection out of the box.

The negative assertion matters: checking only that the two expected repositories exist fails to detect when an out-of-scope repository was also registered.

If the experimental repository gets swept into a broad scan root, the test can catch the unexpected bean or the context may fail before the assertion due to misconfiguration. Both are signals to re-examine registration sources.

### 11.3. Bean Existence Does Not Prove Store Functionality Works

Some components may connect or validate lazily. Therefore, context startup and bean existence are not enough to conclude MongoDB is reachable or every query method executes properly.

Add checks aligned with your goals:

| Goal | How to observe |
| --- | --- |
| Right repository set | Expected beans present, out-of-scope beans absent. |
| JPA actually persists | Save entity and read back against an appropriate test database. |
| MongoDB actually persists | Save document and read back via MongoDB repository on a test instance. |
| Read model linked to source order | Verify `sourceOrderId` is propagated properly along the application flow. |
| Query methods or projections | Create fixtures with matching/non-matching data and verify results against real stores. |
| Auditing | Enable proper infrastructure per module and verify corresponding operation metadata. |

A test crossing both stores still needs to state its limits. For instance, creating a JPA entity and manually creating a document in a test proves two basic persistence paths, yet does not prove the application's read-model synchronization mechanism is implemented properly.

### 11.4. Test Each Configuration Separately When Diagnosing

If an issue lies in scope, you can create a test context importing only the JPA configuration, then one importing only the MongoDB configuration, with corresponding test infrastructure.

In such isolated tests, control auto-configuration and remaining registration sources. If a JPA test still lets a MongoDB mechanism auto-register repositories, results no longer accurately answer questions about the configuration under test alone.

Once each configuration is right, a full-application test helps detect overlaps that only appear when both are present together. The two test scopes complement each other.

## 12. Separating Packages Does Not Create Shared Transactions or Cross-Store Joins

The example may have a flow:

```text
1. Save order via OrderJpaRepository.
2. Create or update OrderViewDocument via OrderViewMongoRepository.
```

If the first step commits and the second fails, having separated packages does not automatically roll back the JPA data. A typical transactional annotation also does not automatically turn two technologies into one shared atomic transaction.

The application must choose an appropriate consistency mechanism, such as a synchronization flow with explicit error handling or an event-driven read-model update mechanism with recovery capability. This lesson does not implement that mechanism; it clarifies which repository group owns each persistence path.

Similarly, `OrderViewDocument` is a separately stored model. It does not become a Commons projection interface just because its name contains `View`. Projections describe query result shapes; a read model in another store carries its own data lifecycle and synchronization responsibility.

Keeping this distinction clear prevents a common misunderstanding: configuring repositories does not mean all relationships between stores are automatically managed by the framework.

## 13. Sequence to Narrow a Broadly Scanning Project to Clear Scopes

This can be done in small steps in a real project:

1. List repository groups by store and the infrastructure they are intended to use.
2. Choose separate root packages for each group; inspect subpackages that will be included as well.
3. Move repositories and update imports at usage sites according to the chosen structure.
4. Place markers right at the intended scan boundaries or declare exact package names.
5. Update each `@Enable...Repositories` configuration and verify it is loaded.
6. Cross-check domain mappings, factories/templates, and transaction managers for each group.
7. Inspect legacy scan sources that have overlapping or overly broad scopes.
8. Verify the bean set has both required presence and required absence conditions.
9. Verify actual CRUD/query paths needed on each store.

There is no need to simultaneously change packages, IDs, schemas, mapping strategies, and database types to fix a scope problem. Separating those changes makes results clearer to diagnose.

Common errors:

| Symptom | Where to check |
| --- | --- |
| Missing repository after moving packages | Did the marker move with it, and does the scan root still include the interface? |
| Experimental repository still has a bean | Is a broad root configuration or another auto-configuration path registering it? |
| Module cannot be identified | Do the interface and domain type carry clear store signals? |
| JPA reports domain type unmanaged | Does the right factory's persistence unit include the entity? |
| MongoDB uses the wrong database | Is the template configured for the group correct? |
| Two stores cause bean name collision | Do interfaces share a simple name or have duplicate registration sources? |
| `@Qualifier` fails to fix startup | Is the error happening at registration/mapping before injection? |
| One store works, the other fails to connect | Are dependencies, configuration, and environment prepared separately for each store? |

Logs about module identification and counts of repositories found can assist investigation, yet a total count does not tell you every interface bound to the right group. Cross-check directly against the repositories the application expects to use.

## 14. Scenario Exercises

### Exercise 1: Two Differently Named Markers in the Same Package

`JpaRepositoryPackage` and `MongoRepositoryPackage` are both placed in `com.example.orders`. Both configurations use their respective markers. Are the scopes separated?

**Hint:** No. Both markers specify the same root package. They must be placed at different package boundaries matching the groups to scan.

### Exercise 2: Repository in Another Build Module

The MongoDB group is moved to a separate artifact yet remains under a package root currently scanned broadly by JPA. The application brings both artifacts into runtime.

**Hint:** Build modules do not automatically isolate scanner visibility within the same context. Package boundaries for JPA and MongoDB configurations must still be explicit.

### Exercise 3: Right Package, Wrong Entity

`OrderJpaRepository` sits in the JPA branch, yet its domain type is mapped only as a MongoDB document.

**Hint:** Packages do not convert mappings between stores. A repository must have a domain type valid for the executing module and persistence unit.

### Exercise 4: Two Persistence Units Both Using JPA

Order and report repositories are split into two packages, yet both still use a single default factory.

**Hint:** Packages select interfaces. You must configure proper factories, datasources, entities, and transaction managers, then bind each group to its corresponding infrastructure.

### Exercise 5: All Expected Beans Are Present

A test confirms both primary repositories have beans, yet an experimental repository is also scanned. Why didn't the current test catch it?

**Hint:** The test only checked required presence. Add a condition verifying out-of-scope repositories are not registered and check whether any broad scan source remains active.

Package separation is effective when each repository group has clear ownership: **which scan root evaluates it, which module identifies it, and which factory or template executes it**. This boundary enables using Commons abstractions in multi-store applications while preserving each data path's distinct mapping, connectivity, queries, and consistency guarantees.