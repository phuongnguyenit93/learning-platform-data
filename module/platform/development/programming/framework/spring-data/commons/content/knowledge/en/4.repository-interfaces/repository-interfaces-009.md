# Store-Specific Interfaces Such as JpaRepository or MongoRepository

Spring Data Commons provides shared contracts such as `Repository`, CRUD operations, pagination, sorting, and query support models. When working with a specific storage technology, applications often use interfaces provided by the integration module, such as `JpaRepository` from Spring Data JPA or `MongoRepository` from Spring Data MongoDB.

These interfaces both reuse common abstractions and expose store capabilities and semantics. Seeing a `save` method in two places does not mean both repositories share the same object lifecycle, update behavior, or transaction mechanism.

This lesson belongs to the **Repository Interfaces** chapter, focusing on choosing interfaces by technology, reading store-specific capabilities accurately, and keeping clear boundaries between business logic and data integration.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish Commons interfaces from store-module interfaces.
- Explain the roles of `JpaRepository` and `MongoRepository`.
- Recognize differences among saving a JPA entity, saving a MongoDB document, flushing, and inserting.
- Choose mappings, ID types, and annotations according to the module in use.
- Know when to use a store-specific interface directly and when to expose a narrower contract to callers.
- Organize repositories when an application uses multiple stores and identify what requires integration testing.

## 2. Where Do Common Interfaces and Store-Specific Interfaces Fit?

| Group | Role | Example |
| --- | --- | --- |
| Repository identifier | Describes domain type and ID type for repository infrastructure processing | `Repository<T, ID>` |
| Common operation contracts | Expresses saving, reading, deleting, pagination, or sorting | Commons CRUD and sorting interfaces |
| Additional query contracts | Provides a way to express or execute queries when supported by the module | Query by Example, corresponding Querydsl executors |
| Store interfaces | Combines shared APIs with technology-specific capabilities | `JpaRepository`, `MongoRepository` |
| Application interfaces | Expresses business data usage needs | `CustomerLookup`, `CustomerRegistration` |

A store-specific interface is processed by the corresponding module's repository factory. The underlying implementation may use `EntityManager`, MongoDB operations, or other module infrastructure.

```text
Application repository interface
        |
        +-- JpaRepository
        |       -> JPA repository factory
        |       -> EntityManager / JPA provider
        |       -> relational database
        |
        +-- MongoRepository
                -> MongoDB repository factory
                -> MongoDB operations and driver
                -> MongoDB
```

The diagram represents two alternatives, not a single repository extending both at once. An interface combining every store cannot synthesize a single implementation with uniform semantics.

Exact inheritance relationships, return types, and additional methods can change across version lines. When using a specific method, verify against the API of your actual dependencies rather than relying on an inheritance diagram from another version.

## 3. `JpaRepository`: Repository Tied to the JPA Model

`JpaRepository<T, ID>` belongs to package `org.springframework.data.jpa.repository`. It is meant for JPA-mapped entities and requires matching JPA infrastructure.

Key concepts behind the repository include:

- Entities and relational mapping metadata.
- `EntityManager` and the persistence context.
- Entity states, such as managed or detached.
- `persist`, `merge`, dirty checking, and `flush` mechanisms.
- Relational database transactions and constraints.

Not all of these concepts are defined by Commons. They explain why the JPA interface includes methods or behaviors that have no equivalent meaning on a document store.

### 3.1. JPA Model Example

The following examples share a business enum:

```java
package example.customer.model;

public enum CustomerStatus {
    ACTIVE,
    SUSPENDED
}
```

The JPA example uses the Jakarta Persistence namespace, suitable for a library set supporting that namespace. Place each public type in its own file.

```java
package example.customer.jpa;

import java.util.Objects;

import example.customer.model.CustomerStatus;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Enumerated;
import jakarta.persistence.EnumType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "customers")
public class JpaCustomer {
    @Id
    @GeneratedValue
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false)
    private String email;

    @Enumerated(EnumType.STRING)
    private CustomerStatus status;

    protected JpaCustomer() {
    }

    public JpaCustomer(String email) {
        this.email = Objects.requireNonNull(email, "email");
        this.status = CustomerStatus.ACTIVE;
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getEmail() {
        return email;
    }

    public CustomerStatus getStatus() {
        return status;
    }

    public void changeEmail(String email) {
        this.email = Objects.requireNonNull(email, "email");
    }
}
```

`@GeneratedValue` in this example leaves strategy selection to the provider's default configuration. In real projects, ID strategy, schema, and migrations must be chosen appropriately for the database engine. This mapping snippet does not provide a datasource or initialize the database itself.

The repository can declare:

```java
package example.customer.jpa;

import java.util.Optional;

import example.customer.model.CustomerStatus;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface JpaCustomerRepository
        extends JpaRepository<JpaCustomer, Long> {

    Optional<JpaCustomer> findByEmail(String email);

    Page<JpaCustomer> findByStatus(
            CustomerStatus status,
            Pageable pageable);
}
```

The `Long` generic matches the ID in the sample model. JPA is not restricted to `Long`; the ID type must match the actual mapping.

`Optional` expresses an expectation of zero or one result. It does not create a unique constraint on `email` by itself. If business rules require unique emails, design and enforce that constraint separately.

### 3.2. `save` Involves `persist` or `merge`

In Spring Data's standard JPA implementation, `save` chooses `persist` or `merge` based on new-entity detection. Detection may inspect version metadata, ID, or a configured mechanism.

Do not oversimplify `save` to "if ID is present, run SQL update." Entity state, metadata, and JPA provider behavior all play a role.

With a detached entity, `merge` can return a managed instance different from the input instance. Therefore, usage should follow the contract:

```java
JpaCustomer persisted = repository.save(customer);
```

Using the returned value is also a good habit under the general save contract, even when a particular case may mutate the input instance directly.

### 3.3. Dirty Checking Is Not a Universal Capability of Every Repository

If an entity is managed in a persistence context within an appropriate transaction boundary, property changes can be persisted via dirty checking. Not every modification requires a direct `save` call for JPA to notice it.

This does not mean calling a setter anywhere automatically writes to the database. You must consider whether the entity is still managed, how the transaction is active, and when flushing occurs.

Nor can you carry this assumption over to `MongoRepository`. The two stores have different object lifecycles.

## 4. Flush, Commit, and JPA Batch Operations

### 4.1. `flush` Synchronizes Changes, It Is Not Commit

Methods such as `flush` or `saveAndFlush` are tied to JPA mechanics. Conceptually:

```java
JpaCustomer persisted = repository.saveAndFlush(customer);
```

The call asks to save the entity and then flush pending changes in the persistence context. Flushing does not mean the transaction has committed.

```text
Entity state changes
        -> flush: synchronize changes via JPA mechanism
        -> commit: finalize transaction if successful
```

A transaction can still roll back after a flush. When statements are emitted also depends on the provider and operation; do not read the diagram as meaning every statement always waits for one single point.

Flushing can cause some constraint errors to surface earlier, but it does not guarantee every error can only occur at flush time. Whether data is visible to other transactions still depends on commit, isolation level, and the database system.

Therefore, `saveAndFlush` is not a "safer for every scenario" or universally faster variant of `save`. Calling flush too frequently can hinder optimization and increase unnecessary synchronization round-trips.

### 4.2. "Batch" in Method Names Requires Accurate Semantic Reading

Bulk delete methods such as `deleteAllInBatch` behave differently from loading each entity and deleting one by one. When using them, examine:

- The scope of data affected.
- Whether entity lifecycle callbacks run the way single-entity deletes do.
- How JPA-level cascades and database constraints or triggers differ.
- Whether the persistence context still holds entities out of sync with database state.
- How flushing, refreshing, or clearing the context should be handled in that flow.

In particular, do not invoke bulk deletes and assume every entity callback and JPA cascade runs just like individual deletes. The database also has its own constraints; the two layers must not be conflated.

`saveAll` under the shared contract also does not promise a single batch SQL statement. Actual batching still depends on the provider, ID strategy, and configuration.

## 5. `MongoRepository`: Repository Tied to MongoDB Documents

`MongoRepository<T, ID>` belongs to package `org.springframework.data.mongodb.repository`. It uses the document model, mapping, and MongoDB infrastructure of the module.

Key concepts include:

- Documents and collections.
- Mapping Java properties to stored fields.
- The `_id` identifier and type conversions.
- Document saving, inserting, and field-level updates.
- Indexes, write concerns, and related deployment requirements.

These concepts are not renamed copies of tables, entities, and persistence contexts in JPA.

### 5.1. Dedicated MongoDB Model Example

```java
package example.customer.mongo;

import java.util.Objects;

import example.customer.model.CustomerStatus;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
public class MongoCustomer {
    @Id
    private String id;

    @Version
    private Long version;

    private String email;
    private CustomerStatus status;

    protected MongoCustomer() {
    }

    public MongoCustomer(String email) {
        this.email = Objects.requireNonNull(email, "email");
        this.status = CustomerStatus.ACTIVE;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getEmail() {
        return email;
    }

    public CustomerStatus getStatus() {
        return status;
    }

    public void changeEmail(String email) {
        this.email = Objects.requireNonNull(email, "email");
    }
}
```

A `String` ID is a choice of this MongoDB example, not a mandatory rule for all documents. ID generation, conversion, and storage must be examined alongside module mapping.

Matching repository:

```java
package example.customer.mongo;

import java.util.Optional;

import example.customer.model.CustomerStatus;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface MongoCustomerRepository
        extends MongoRepository<MongoCustomer, String> {

    Optional<MongoCustomer> findByEmail(String email);

    Page<MongoCustomer> findByStatus(
            CustomerStatus status,
            Pageable pageable);
}
```

Both sample repositories express similar queries at the requirement level. They use two different persistence models and ID types to make each adapter's choices clear.

### 5.2. `insert` Expresses the Intent to Create New

`MongoRepository` has `insert` methods tied to the intent of inserting new documents. Example:

```java
MongoCustomer inserted = repository.insert(
        new MongoCustomer("an@example.test"));
```

If the operation collides with an existing identifier value or another unique constraint, it is not interpreted as a request to update that document. The application must handle errors according to the contract and actual constraints.

`save` carries save semantics per the module's mechanism, where new/existing state and metadata can affect execution. Do not replace every `insert` with `save`, or vice versa, merely because both can store a new document in a simple case.

Choose the API according to business intent and desired semantics: strict creation, state persistence, or conditional field updates.

### 5.3. Saving Documents Is Not JPA Dirty Checking

After reading a document into a Java object, modifying properties does not create a JPA-style persistence context to persist changes at transaction end.

The application must invoke an appropriate save or update operation. For field-level updates, atomic operations, or versioned conditions, you may need the module's data-operation API, such as `MongoTemplate`, or a suitable fragment.

Do not assume `save` patches only the fields touched by setters. It saves data according to the mapping and semantics of that execution path. If business rules should modify only a few fields, pick a clearly scoped update mechanism rather than relying on assumptions about in-memory objects.

### 5.4. MongoDB Has No `flush` Equivalent to a JPA Persistence Context

If business code depends on `flush`, identify what it actually wants: early error detection, write acknowledgment, constraint checking, or ensuring a transaction boundary.

When moving to MongoDB, map that need to the appropriate MongoDB mechanism. Adding an empty `flush` method to an adapter does not preserve the original contract.

## 6. Comparing Capabilities at the Right Layers

| Aspect | `JpaRepository` | `MongoRepository` |
| --- | --- | --- |
| Providing module | Spring Data JPA | Spring Data MongoDB |
| Storage model | JPA-mapped entities | MongoDB-mapped documents |
| Operational infrastructure | `EntityManager`, provider, and relational database | MongoDB operational infrastructure and driver |
| Sample metadata | `@Entity`, JPA ID/version annotations | `@Document`, Spring Data ID/version annotations |
| Object lifecycle | Persistence context and managed/detached states | No equivalent JPA managed-entity dirty checking mechanism |
| Typical store-specific operations | Flush, save-and-flush, API bulk deletes | Document insert and MongoDB-model integrations |
| Fine-grained updates | Depends on JPA, update queries, or custom implementation | Can use MongoDB field-level update operations |
| Declared queries | JPQL or native SQL per configuration | MongoDB expressions and operators |
| Transactions | Requires compatible JPA transaction infrastructure | Requires MongoDB support, configuration, and compatible deployment topology |
| Indexes and uniqueness | Schemas, constraints, migrations, and RDBMS | Indexes, index-creation configuration, and operational procedures |

This table does not rank the capabilities of the two stores. It highlights where to inspect when APIs share names yet execute differently.

## 7. Annotations with the Same Name Do Not Mean the Same Type

For example, `@Id` and `@Version` appear in both models but are imported from different packages:

| Meaning | JPA example using Jakarta Persistence | MongoDB example |
| --- | --- | --- |
| Identifier | `jakarta.persistence.Id` | `org.springframework.data.annotation.Id` |
| Version | `jakarta.persistence.Version` | `org.springframework.data.annotation.Version` |
| Persistence type | `jakarta.persistence.Entity` | `org.springframework.data.mongodb.core.mapping.Document` |

Read imports when inspecting code, not just annotation names. If a project belongs to a generation using a different namespace, align entities, provider, and module to that exact set.

Having a `version` field or annotation on a model also does not prove every write path enforces concurrency control. Direct update APIs, bulk operations, or commands from external systems may behave differently; identify which write paths participate in versioning rules.

Similarly, auditing fields require module configuration and execution hooks. Merely extending `JpaRepository` or `MongoRepository` does not automatically populate creator, modifier, or timestamps.

## 8. Same Derived Query Names, Different Actual Queries

The two sample `findByStatus` methods both rely on Java properties and Spring Data conventions. Each module translates that condition into an operation the store supports.

You cannot infer from a method name that:

- Every operator is available in both modules.
- Strings are compared identically regarding case, accents, or collation.
- Nested paths have identical cost or join mechanics.
- `null` and missing fields always carry the same meaning.
- Queries will use equivalent indexes.

### 8.1. Query Annotations Belong to the Module

When using `@Query`, verify the exact annotation and its query language. A JPQL expression cannot be copied into a MongoDB query annotation and expected to run.

Entity class and property names in JPQL also differ from native SQL table/column names. Likewise, MongoDB queries must be understood alongside field mapping and the module's value conversion capabilities.

### 8.2. Store-Specific Interfaces Do Not Automatically Include All Extensions

Choosing `JpaRepository` does not mean every capability in Spring Data JPA is already exposed. For instance, when specifications are needed, you typically add a contract such as `JpaSpecificationExecutor` according to needs and version support.

Querydsl also requires dependencies, generated query types, and integration from the corresponding module. Do not treat it as an automatic feature simply because the repository is a store-specific interface.

Query by Example, projections, and other return types must be evaluated against the API of the module in use. Having a shared abstraction is a starting point for reusing expression styles, not a promise that every store shares an identical feature set.

## 9. Pagination and Projections Still Require Checking Execution Capability

Both repositories can accept the same request:

```java
Pageable request = PageRequest.of(
        0,
        20,
        Sort.by("email").ascending());
```

The example requires importing `Pageable`, `PageRequest`, and `Sort` from `org.springframework.data.domain`. The `email` property must be mapped and sortable in the corresponding model.

What is shared is how pages and ordering are described. The cost of fetching pages, counting totals, handling large offsets, and utilizing indexes must be evaluated on the real store.

If multiple records share the same email and the application needs deterministic ordering, add a tie-breaker criterion such as ID per the model. However, deterministic ordering still does not create a consistent data snapshot across multiple requests during concurrent updates.

With projections, the return type may contain only ID and email. Check how the module constructs projections and actual queries before concluding only those fields are read from the store.

## 10. When Should You Use a Store-Specific Interface Directly?

### 10.1. When the Technology Is an Explicit Application Choice

If an application has chosen JPA and needs flush or JPA-specific behavior, depending on `JpaRepository` in the persistence layer is an explicit choice. Maintainers immediately see which APIs and documentation apply.

Similarly, if an application stores documents and needs explicit insert intent, `MongoRepository` can express that need better than a custom interface hiding all details without conveying semantics.

There is no need to hide technology names everywhere behind multiple layers just to make repositories look generic. An extra boundary has value when it protects a business contract, reduces dependencies for callers, or creates a meaningful translation seam.

### 10.2. When Only a Small Slice of the API Is Needed

Extending a store interface also exposes its entire method set. If a caller only needs lookups, you can:

- Expose a lookup service or narrow application interface outward.
- Selectively declare methods on an interface based on `Repository`, if suitable for module mechanics and configuration.
- Keep the broad repository in the persistence layer, used only by components that legitimately need it.

Do not name an interface "read-only" while still inheriting full write and delete operations without examining the impact. Names do not remove inherited methods.

### 10.3. When You Might Switch Stores in the Future

Describe the business behavior that must remain invariant first. For example, "look up a customer by normalized email within an organization" is more concrete than "have a generic repository."

Then a JPA adapter and a MongoDB adapter can each use their own repository to satisfy that contract. IDs, mappings, queries, and data constraints are handled per store.

Replacing `extends JpaRepository` with `extends MongoRepository` does not automatically migrate schemas, relationships, indexes, callbacks, transactions, or existing data. That is an integration-model change, not just an import swap.

## 11. Organizing an Application with Multiple Stores

An application may use JPA for transactional business data and MongoDB for certain document data. In that case, define clearly which module manages which repository.

A possible package layout:

```text
example.customer.model
    CustomerStatus

example.customer.jpa
    JpaCustomer
    JpaCustomerRepository

example.customer.mongo
    MongoCustomer
    MongoCustomerRepository
```

Extending a store-specific interface helps indicate the target module. Domain mappings and repository scanning scopes are also critical signals when multiple modules sit on the classpath.

With explicit scanning configuration, you can scope by marker classes:

```java
@Configuration
@EnableJpaRepositories(basePackageClasses = JpaCustomerRepository.class)
class JpaRepositoryConfiguration {
}
```

```java
@Configuration
@EnableMongoRepositories(basePackageClasses = MongoCustomerRepository.class)
class MongoRepositoryConfiguration {
}
```

The respective annotations belong to `org.springframework.context.annotation`, `org.springframework.data.jpa.repository.config`, and `org.springframework.data.mongodb.repository.config`.

This only illustrates scoping repository scanning. JPA still needs entity mappings and a suitable `EntityManagerFactory`; MongoDB still needs a client, database, and operational infrastructure. When multiple connection sources exist, repositories must also be bound to the right infrastructure beans per module configuration.

Do not put mixed annotations from multiple stores on one domain and assume store detection will stay unambiguous. When a repository relies only on generic interfaces or metadata with multiple integration cues, verify how modules classify repositories and avoid unintended overlapping scans.

## 12. Transactions Across Two Repository Types Require Separate Decisions

These two calls do not automatically form an atomic transaction spanning both stores:

```text
Save customer via JpaRepository
        |
        v
Save supplementary document via MongoRepository
```

If the second step fails, the application must decide how to handle the first step's state. You must identify which transaction manager participates, which resources are managed, and the business consistency strategy.

A single transaction annotation does not automatically coordinate every datasource and store type into one resource. For MongoDB, transaction support also depends on configuration and a deployment topology meeting its requirements.

If a business flow spans multiple stores, you may need compensating actions, events, or appropriate synchronization mechanisms. Choose the solution based on atomicity requirements and operational realities, not simply because both repositories live in the Spring Data ecosystem.

Both interfaces in this lesson are imperative APIs. If moving to reactive, you need the corresponding reactive interfaces, modules, drivers, and transaction mechanisms—not merely replacing return types with publishers.

## 13. Integration Testing Around Key Differences

Tests mocking `JpaRepository` or `MongoRepository` can be useful for service orchestration logic. They do not prove mapping, query generation, or store persistence semantics.

| Area to verify | JPA example | MongoDB example |
| --- | --- | --- |
| Repository initialization | Entities recognized, provider and repository factory active | Document mapping and repository factory active |
| Creating new records | ID, version, and post-save state match expectations | ID, version, and post-save document match expectations |
| Updating | Managed/detached and merge handled properly | Save/update path modifies exact intended fields |
| Store-specific operations | Flush, rollback after flush, or bulk deletes as needed | Strict insert, duplicate-key handling, or conditional updates |
| Queries | Derived queries, JPQL/native queries, and projections | Derived queries, MongoDB expressions, and projections |
| Pagination | Content, totals, ordering, and acceptable cost | Content, totals, ordering, and suitable indexes |
| Concurrency | Version, locks, or constraints used on write paths | Version, atomic updates, or constraints used on write paths |
| Auditing | Configuration and callbacks actually fire on write paths | Configuration and callbacks actually fire on write paths |

Pick scenarios the application actually uses. You do not need to re-test every framework method, yet you must have evidence for the store-specific assumptions your business logic depends on.

When debugging errors, separate the layers: incompatible dependencies, wrong repository scanning, wrong mapping, unsupported queries, connection configuration, or data constraints. Adding a new parent interface cannot fix errors in those other layers.

## 14. Practice Scenario: Migrating a Customer Registration Feature

A service currently uses JPA, calls `saveAndFlush`, and returns the customer ID. The team wants to move the feature to MongoDB and proposes changing the repository to `MongoRepository`.

Analyze at least the following points:

1. **ID:** Does the API expose a `Long` ID? If the new model chooses another type, how does the external contract change?
2. **Uniqueness:** Where is email normalized and constrained? Declaring `findByEmail` alone is not enough to prevent two concurrent creation requests.
3. **Purpose of flush:** What was the service using it to observe? Map that need to an appropriate mechanism rather than stubbing an empty method.
4. **Creation intent:** Should the MongoDB path use `insert` or `save` according to the registration contract?
5. **Transactions:** Must other operations succeed atomically alongside creating the customer?
6. **Auditing and versioning:** Is the new mechanism enabled and covering all required write paths?
7. **Existing data:** Do the mapping and data migration process preserve business rules?

An application contract like `registerCustomer` can stay stable if adapters fulfill the same defined behavior. The repository inside each adapter is still chosen per store, without forcing store-specific operations into meaningless generic method names.

## 15. Common Misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Since both have `save`, updates work the same way." | The save contract has shared parts; entity/document lifecycle and execution depend on the module. |
| "`saveAndFlush` means already committed." | Flush does not replace commit; the transaction can still roll back or fail later. |
| "MongoDB auto-saves changes when mutating a read object." | There is no JPA-style persistence context and dirty checking; call an appropriate save/update operation. |
| "`insert` is just another name for `save`." | Insert expresses creation-only intent; distinguish it from saving or updating. |
| "Since both are named `@Id`, either import works." | The annotation package determines which metadata the integration technology recognizes. |
| "Extending `JpaRepository` gives every JPA extension." | Certain capabilities require additional contracts and dependencies as needed. |
| "Changing only the interface finishes switching stores." | Mappings, IDs, queries, indexes, transactions, data, and business behavior remain. |
| "Two repositories in one service automatically share a transaction." | You must identify resources, transaction managers, and the actual consistency mechanism. |

## 16. Self-Check Questions

### Question 1

Why does `JpaRepository` have a flush operation, and why shouldn't you add an empty flush to a MongoDB adapter?

**Suggested answer:** Flush is tied to JPA's persistence context mechanism. An empty method does not satisfy the application's original need; identify and implement the corresponding behavior for the new store.

### Question 2

A detached JPA entity is saved using `save`. Why should you keep the returned value?

**Suggested answer:** The `merge` path can return a managed instance different from the input instance. Use the returned result per the save contract rather than assuming the input always holds the final state.

### Question 3

Both repositories declare `findByStatus(CustomerStatus, Pageable)`. Is that enough basis to conclude performance, collation, and count queries are identical?

**Suggested answer:** No. Condition and page descriptions may look similar; mapping, query language, indexes, and execution plans depend on the store.

### Question 4

Is having `@Version` on both models enough to prove all direct updates prevent lost overwrites?

**Suggested answer:** Not enough. Verify whether each operation path participates in version checking and handle conflicts per the application contract.

### Question 5

When an application uses only one store type and genuinely needs store-specific APIs, is it mandatory to hide them behind multiple generic interface layers?

**Suggested answer:** No. You can use store-specific interfaces at an appropriate boundary. Extra layers add value when they protect a business contract or meaningfully reduce caller coupling.

### Question 6

What must an application using both JPA and MongoDB clarify besides dependency versions?

**Suggested answer:** Mappings, repository scanning scopes, infrastructure beans bound to each module, transactions, indexes, and data rules. Having matching JARs does not replace configuration and verifying behavior against the store.