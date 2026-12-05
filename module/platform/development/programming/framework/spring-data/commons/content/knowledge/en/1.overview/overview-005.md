# Distinguishing Shared Contracts from Store-Specific Behavior

Spring Data Commons provides shared abstractions for working with data: repositories, CRUD, query descriptions, pagination, sorting, projections, Query by Example, and auditing metadata. These abstractions establish a familiar vocabulary across Spring Data modules. However, how data is persisted, supported query operators, transaction mechanisms, and when changes become visible still depend on the integration module and underlying data store.

For example, two repositories may both declare `save`, `findById`, and accept `Pageable`, yet one works with entities in a relational database while the other works with documents. API similarity reduces relearning effort; it does not automatically make two storage models equivalent.

This lesson belongs to the **Overview** section of Spring Data Commons, focusing on reading shared contracts accurately, identifying what each store determines, and setting appropriate boundaries when building applications.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish the roles of Spring Data Commons, a store-specific Spring Data module, and the underlying database management system.
- Read a repository interface without inferring unwarranted guarantees about SQL, performance, transactions, or consistency.
- Explain why a derived query, projection, or Example that works in one module may not work in another.
- Identify the configuration and metadata required for auditing, identity, and update control to operate.
- Design clear business contracts while leveraging store-specific capabilities in the right places.

## 2. Three layers to separate when reasoning

In this lesson, **store** refers to the kind of data store integrated by a Spring Data module—such as JPA with a relational database, MongoDB, Redis, or Elasticsearch. Actual capabilities also depend on module version, driver, configuration, and server version.

| Layer | Role | Example questions belonging to this layer |
| --- | --- | --- |
| Spring Data Commons | Defines shared APIs, models, and infrastructure for Spring Data modules | What information does `Pageable` carry? How does `Optional<T>` represent a result? |
| Store integration module | Creates repository implementations, handles mapping, interprets queries, and connects to storage technology | Is this method name supported? Which storage field does a Java property map to? |
| DBMS and runtime environment | Executes operations, manages indexes, constraints, transactions, and data visibility | Is there a suitable index? What isolation level applies to the query? Is a newly saved record visible to search yet? |

Beyond these three layers, the application also has its own **business contract**: whether emails are unique, whether an order can be created twice, which users may modify data, and which steps must succeed together. Repositories do not infer those requirements from method names on their own.

A useful sanity check is to ask: "Which API promises this, which module implements it, and where is it enforced?" If you cannot point to where it is enforced, you are relying on an assumption.

## 3. What does a shared contract actually tell you?

### 3.1. Generic types define the domain of operations

Consider a customer management application. The model has `Customer`, identifier type `String`, properties `email`, `status`, and enum `CustomerStatus`.

```java
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String>,
                PagingAndSortingRepository<Customer, String> {

    Optional<Customer> findByEmail(String email);

    Page<Customer> findByStatus(
            CustomerStatus status,
            Pageable pageable);
}
```

This is an illustrative repository declaration. `Customer` and `CustomerStatus` are the application's domain types; mapping for `Customer` must be added according to the module actually used. The snippet also assumes that module supports repositories, the corresponding queries, and the return types.

From this interface, you can read:

- The repository operates on `Customer` with identifier type `String`.
- The application requests CRUD operations and sorting/pagination operations via the two corresponding interfaces.
- `findByEmail` expresses a query returning a single result or no result.
- `findByStatus` requests paged results and accepts pagination parameters from the caller.

You cannot yet conclude which table holds the data, whether `email` has a unique index, which index a query will use, or whether consecutive calls share a transaction. Creating the repository bean also requires an integration module and proper repository configuration; putting Spring Data Commons on the classpath alone does not create a connection to any data store.

### 3.2. CRUD expresses operations, not storage commands

| Shared API | Meaning you can rely on | What to check in the module or store |
| --- | --- | --- |
| `save(entity)` | Saves the entity and returns the saved entity; callers should use the returned value | New-entity detection, ID generation, insert/update/merge, update scope, and when changes are flushed |
| `saveAll(entities)` | Saves the supplied entities per the API contract | Whether batching is optimized, how many round-trips occur, and how partial failures behave |
| `findById(id)` | Looks up by identifier, possibly returning empty | ID mapping, type conversion, access path, and data visibility |
| `existsById(id)` | Checks existence by identifier | Actual query executed, cost, and whether data could change immediately after checking |
| `count()` | Retrieves entity count within the repository scope | Counting cost and how the DBMS executes it |
| `deleteById(id)` | Requests deletion by identifier within the API contract | Related constraints, callbacks, cascades, and concurrency handling |

Do not infer that `saveAll` is "a single batch statement that succeeds or fails atomically." Those are two independent properties: batch optimization and atomicity. Both must be examined separately.

With `save`, the contract-safe way to use it is to capture the return value:

```java
Customer persisted = customerRepository.save(customer);
String customerId = persisted.getId();
```

The returned value may carry a generated ID, version, or state processed during persistence. Do not assume the input instance is always the instance holding full post-operation state.

Nor should you treat `save` as a partial update of only the fields you just changed. If business logic requires an atomic partial update on specific fields, select an update API or update query supported by the module and clearly define concurrency conditions.

### 3.3. Return types do not create data constraints

`Optional<Customer> findByEmail(...)` expresses the expectation of at most one result. It does not create a unique index on email. If actual data contains multiple matches, handling follows the module's single-result query contract; the application must not assume the system will arbitrarily pick one record.

If email must be unique, define normalization rules, uniqueness scope, and a corresponding constraint mechanism. For example, "unique within each organization after case normalization" differs from "unique on the raw stored email string."

## 4. From method call to store behavior

A generalized repository query flow looks like:

```text
Call from application
        |
        v
Repository proxy generated by Spring Data module
        |
        v
Determine implementation or query to execute
        |
        v
Read domain metadata and module mapping
        |
        v
Translate into operation supported by the store
        |
        v
Driver / data-access technology / DBMS
        |
        v
Convert result to declared return type
```

This flow helps explain two key limitations.

First, an interface that is valid Java is not necessarily a valid repository for the module in use. The module might not support a particular operator, return type, or mapping style. Errors may surface at repository initialization or at runtime, depending on the case.

Second, the same declaration does not imply the same execution plan. The store may express conditions as SQL, document queries, or another mechanism. Indexes and data distribution continue to determine actual cost.

Commons supplies shared components for this mechanism; concrete implementations and support limits belong to each module. Do not picture Commons as an engine that automatically translates every query into every storage language.

## 5. Typical differences between stores

| Aspect | Example differences | Design implication |
| --- | --- | --- |
| Data model | JPA works with entities and relational mapping; MongoDB works with documents; Redis has specialized data structures | Domain models and relationship representations may need to change |
| Entity state | JPA has a persistence context and managed entities; document repositories do not offer that same lifecycle | Do not rely on dirty checking as a universal property of every repository |
| Save and update | How new vs. existing is detected, merging, document writes, or field updates depend on module and API | Verify the scope of written data and overwrite behavior |
| Querying | Operators, specialized expressions, full-text or geospatial search differ | Isolate store-specific queries and confirm support |
| Relationships | Joins, references, embedded documents, and related-data loading use different mechanisms | Do not treat a property path as a guarantee of an efficient join |
| Transactions | Support and configuration depend on technology, topology, and transaction manager | Define business transaction boundaries explicitly |
| Change visibility | For instance, Elasticsearch search results may depend on refresh cycles | Define read-after-write requirements against specific APIs and configurations |
| Indexes and constraints | How indexes or unique constraints are declared, created, and maintained differs | Build constraints into data design and operational workflows |

These differences do not mean one module is strictly "more complete" in every dimension. Each store optimizes for different access patterns. Shared repositories help organize code; choosing a store still starts from data requirements and application behavior.

A repository extending `JpaRepository` or `MongoRepository` explicitly declares a dependency on that module. That is appropriate when the application needs that module's capabilities. Impose a store-independence requirement only when it brings real value and you can specify which behaviors must be preserved.

## 6. Derived queries: shared expression style, bounded support

A method name like `findByStatus` expresses a condition based on a domain property. Query derivation uses shared conventions, yet each module decides which parts can be translated into valid queries.

Check four points when reading a derived query:

1. **Does the domain property exist?** Names in the method are resolved against the Java model, not simply copied from storage column or field names.
2. **Does the module support the operator?** Do not assume a keyword usable in one module works in every other module.
3. **Is the return type appropriate?** Single-result queries, lists, `Page`, and `Slice` have different requirements.
4. **How does the store execute that condition?** Case sensitivity, string collation, `null` handling, and query cost must be evaluated in context.

For instance, adding a case-insensitivity flag to an email query is not enough to guarantee the query uses an existing index or aligns with email uniqueness rules. Check both data normalization and store querying capabilities.

### Method names cannot replace constraints and concurrency control

The following sequence contains a race window:

```text
Request A: check that email does not exist
Request B: check that email does not exist
Request A: save customer
Request B: save customer
```

An `existsByEmail` method only reports the outcome of that check at that instant. It does not lock the right to use that email for a subsequent call. If business rules forbid duplicates, you need an appropriate constraint or synchronization mechanism at the storage layer, along with translating conflicts into business responses.

### Declared queries can also be store-specific

Having an annotation named `@Query` in two modules does not mean both annotations share the same language. In JPA, queries can use JPQL or native SQL depending on configuration; in MongoDB, query expressions follow the MongoDB model. Check the annotation's package and the module's documentation.

Capabilities such as `JpaSpecificationExecutor` also belong to JPA's scope. Do not treat them as mandatory capabilities of every Spring Data repository simply because they appear in the Spring Data ecosystem.

## 7. Pagination and sorting: describing a request is not a performance guarantee

### 7.1. `Pageable`, `Page`, and `Slice` serve different roles

`Pageable` describes a pagination request, typically comprising page number, page size, and sort order. `Page` and `Slice` describe results with different levels of information.

| Type | Key information | Considerations |
| --- | --- | --- |
| `Pageable` | Page position, size, and `Sort` | Whether the module and query method support it; sensible size limits |
| `Page<T>` | Page content plus total elements and total pages | Obtaining totals usually requires counting work; do not assume every call always fires exactly two queries |
| `Slice<T>` | A portion of results and whether a next slice exists | Suitable when the UI does not need total counts; how more data is fetched depends on implementation |

Example constructing a request for the first page, up to 20 customers:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(Sort.Order.asc("email"))
        .and(Sort.by(Sort.Order.asc("id")));

Pageable request = PageRequest.of(0, 20, sort);
```

Page numbers in `PageRequest` start at `0`. The example assumes `email` and `id` are valid properties supported for sorting by the module.

Adding a unique key such as `id` as the final sort criterion makes ordering more deterministic when multiple records share the same email. However, this does not create a consistent data snapshot across multiple page fetches. If data changes between calls, offset-based pagination can still experience position shifts.

High-offset pages are also not guaranteed to be fast merely because `Pageable` is used. For large datasets, inspect query plans and keyset or scrolling pagination options supported by the module.

### 7.2. `Sort` does not create indexes

`Sort` expresses desired order by properties and direction. It does not create matching indexes on its own, does not enforce identical string collation across stores, and does not guarantee all `null`-handling options are honored identically.

For example, null-handling options in the sort model may act as hints to the execution layer. Before making that behavior a product requirement, verify that the module and store actually support it.

When accepting sort field names from a public API, map them through an allowlist of permitted fields. That establishes a clear API contract boundary and prevents callers from coupling directly to the entire persistence model.

## 8. Projections and Query by Example

### 8.1. Projections describe the result shape

Suppose a customer list only needs ID and email:

```java
public interface CustomerSummary {
    String getId();
    String getEmail();
}
```

If the module supports this projection form, the repository can declare a method returning `CustomerSummary` to express the desired result shape.

What you can rely on is the return-type contract. What you must verify is how the module instantiates the projection, which properties are supported, and whether the actual query reduces the data read. Do not equate "returning fewer fields" with "always reading only those fields from the store."

Interface projections, DTOs, dynamic projections, and expression-based projections do not share identical support conditions or optimization capabilities. Nested projections must also be evaluated alongside mapping and related-data loading.

Projections also differ from authorization. If an endpoint must not expose sensitive fields, enforce that in API design and access control rather than hoping the persistence layer will not load those fields.

### 8.2. Query by Example uses a shared model with bounded querying power

Query by Example typically uses three components:

- **Probe:** an object holding sample values.
- **`ExampleMatcher`:** describes matching rules, ignored properties, and related settings.
- **`Example`:** combines the probe and matcher to pass to a supported query API.

A module may integrate these abstractions through `QueryByExampleExecutor`. The fact that these types belong to the shared layer does not mean every repository automatically supports Query by Example or that every matching mode is available on every store.

When using Example for a customer search form, decide explicitly:

- Which fields actually participate in conditions and which must be ignored.
- Whether `null` values are ignored or treated as conditions per the matcher.
- Whether primitive fields accidentally carry default values into the probe.
- To what extent exact, prefix, or contains string matching is supported by the module.
- Whether business conditions exceed Example's expressive capabilities.

Do not force a query with complex condition groups, intricate relationships, or aggregations into Example just to keep an apparently generic API. Choose the query approach that fits the requirements first, then assess acceptable store coupling.

## 9. Metadata and auditing: annotations need an execution mechanism

Spring Data has shared abstractions and annotations to describe identifiers, versions, or auditing metadata. Metadata expresses the meaning of a property; the module and configuration determine reading, updating, and using that metadata.

For auditing, common annotations include:

- `@CreatedDate`: creation timestamp information.
- `@LastModifiedDate`: last modification timestamp information.
- `@CreatedBy`: creating principal information.
- `@LastModifiedBy`: last modifying principal information.

For these fields to be populated, auditing must be enabled and configured per module, mapping must be appropriate, and a principal source must be provided when tracking actors. In imperative flows, the principal source is typically exposed via `AuditorAware`; reactive flows have a corresponding abstraction suited to reactive execution.

Points to keep clear:

1. Having annotations is not enough to conclude auditing is active.
2. Writing via a repository, via direct update queries, and from external applications can go through different paths. Identify which write paths trigger auditing.
3. Recording the modifier does not mean verifying that the user had permission to modify.
4. Timestamp and actor fields on a record do not automatically build a full version history of all data states.

Similarly, version metadata only provides update control when the module supports it and the write path actually participates in that mechanism. Simply adding a field named `version` does not prevent two concurrent requests from overwriting each other.

## 10. Transactions, locking, and consistency cannot be inferred from interface names

### 10.1. One method's boundary differs from a business operation's boundary

A business operation may need to create a customer and create a newsletter subscription record together. Two consecutive `save` calls do not prove the two changes are atomic.

```text
Creating customer succeeds
        |
        v
Creating newsletter subscription fails
        |
        v
Must know: does the system keep the first change, roll back, or compensate?
```

The answer depends on whether the components participate in a supported shared transaction, how the transaction manager is configured, and how calls cross transaction boundaries. Some implementations provide default transaction settings for certain methods; that still does not define an entire multi-step business workflow.

Even when `@Transactional` is used everywhere, two configurations can coordinate different resources. For workflows spanning multiple store types or external systems, do not assume this annotation creates an atomic transaction covering everything.

### 10.2. Locking and concurrency control are concrete choices

Pessimistic locking, optimistic locking, and atomic update operations have distinct requirements and support scopes. You cannot carry relational row locking directly over to every store simply by keeping the repository name.

When business logic needs to prevent lost updates, state the desired outcome first: "If the record was modified since the user read it, the update must fail and ask to reload the data." Then pick the store mechanism to fulfill that contract, including how errors map back to the application.

### 10.3. Reactive is a distinct execution model

Abstractions like `ReactiveCrudRepository` represent results reactively, unlike imperative repositories that return values directly or via `Optional`. This is not just swapping interface names: the module must support reactive execution, and auditing principal providers as well as transaction boundaries must match.

Do not conclude an API is non-blocking end to end simply because the application wraps a synchronous call in a reactive type. Actual execution behavior must be examined across all participating components.

## 11. Organizing code so shared parts make sense

Two common needs arise, and the choice should match practical goals.

### 11.1. Using store-specific repositories directly

If an application has chosen JPA and relies on JPA queries or mechanisms, a repository based on JPA APIs is a clear choice. That code makes the technology dependency explicit, helping maintainers know which documentation and mechanics apply.

There is no need to add extra layers merely to hide every technology name. An intermediate layer is useful when it protects a specific application contract, consolidates meaningful conversion logic, or establishes a genuine boundary of change.

### 11.2. Putting a business contract in front of repositories when implementations may vary

Suppose a customer lookup feature must support multiple storage implementations. The application can define its own contract without extending a Spring Data repository:

```java
import java.util.Optional;

public interface CustomerLookup {
    Optional<CustomerView> findByNormalizedEmail(String normalizedEmail);
}
```

`CustomerView` is an application result type. For this contract to be meaningful, you must also specify:

- Which normalization rules apply to email and within what customer scope.
- How many customers an email may map to.
- How non-existence is returned as empty.
- Read-after-write requirements and how data-access errors are represented.

A JPA-based implementation and a MongoDB-based implementation can use separate internal repositories, provided both satisfy that contract. Details such as mapping, query expressions, and indexes live in their respective adapters.

Sharing a single interface does not prove two adapters behave identically. Verify both outputs and business-meaningful properties: uniqueness, case sensitivity, visibility timing, and concurrent update behavior.

### 11.3. Extending repositories with clear scope

When multiple repositories in the same system need a shared group of methods, you can design a base interface or repository fragments using mechanisms supported by the module. For a base repository interface meant only for inheritance, `@NoRepositoryBean` indicates that no repository bean should be instantiated directly from that intermediate interface.

However, adding a method to an interface does not automatically supply an algorithm for every store. If the method requires new behavior, you need an appropriate implementation or query mechanism. A fragment using MongoDB-specific APIs remains a MongoDB-dependent implementation even if attached to a generically named interface.

## 12. Practice scenario: moving a customer list to another store

A development team has a customer listing screen with filtering by status, sorting by email, total count display, and auditing fields. A proposal suggests only changing the dependency because the interface already uses Commons types.

Analyze the proposal requirement by requirement:

| Requirement | Conceptually reusable parts | Parts to verify or re-implement |
| --- | --- | --- |
| Filter by status | Filter intent and application inputs | Enum mapping, query capability, and indexes |
| Sort by email | Ascending/descending intent and business ordering rules | String collation, `null` handling, tie-breaker keys, and cost |
| Display total count | UI need for totals for navigation | Ability to return totals, count cost, and consistency expectations while data changes |
| Return only ID and email | Screen-oriented data shape | Supported projection types and what data is actually read |
| Track creator/modifier and timestamps | Meaning of auditing fields | Configuration, callbacks, time/principal providers, and covered write paths |
| Unique email | Business rule | Constraint mechanism, normalization, and race-condition error handling |

A sound plan preserves the API contract and defined business behavior, then implements mapping, repositories, and configuration for the new store. Before switching over, test scenarios on the real store that are likely to expose behavioral differences.

For instance, testing two concurrent requests creating the same email is far more valuable than only verifying that both repositories expose a `save` method. Testing lists with duplicate sort values or `null`s uncovers differences that testing with a few simple records can miss.

## 13. Common flawed inferences

| Inference | More accurate understanding |
| --- | --- |
| "Both extend `CrudRepository`, so all save behaviors are identical." | Operation contracts overlap; entity lifecycle, mapping, and persistence mechanics must be examined per module. |
| "If a query keyword exists in the shared mechanism, every store must run it." | Check the feature set supported by the module in use. |
| "`Optional` guarantees email is unique." | Return types express expectation; uniqueness constraints must be enforced separately. |
| "`Page` is always cheap and always runs exactly two queries." | Obtaining totals has a cost; execution strategies vary by case. |
| "Switching to a projection guarantees avoiding reading all remaining fields." | Optimization depends on projection type, mapping, and implementation. |
| "Adding auditing provides a complete change history." | Auditing fields and version history are distinct requirements. |
| "`saveAll` is an atomic batch transaction." | The API guarantees neither batch optimization nor atomicity across all stores. |
| "Keeping the interface lets you swap stores without checking behavior." | Cross-check business contracts, queries, data, transactions, and consistency requirements. |

## 14. Self-check on distinguishing contracts

### Question 1

A method returns `Page<CustomerSummary>`. Can you conclude that the query reads only the two projection fields and always executes exactly one count command?

**Suggested answer:** No. The return type specifies the data shape and page metadata to supply. Projection optimization and counting strategies belong to the specific implementation, module, and query.

### Question 2

Two modules both accept `Sort.by("email")`. Is that enough basis to promise users that accented strings, uppercase letters, and `null` values will sort identically?

**Suggested answer:** Not enough. You must define business ordering rules, check each store's string collation and `null` handling, and ensure the implementation satisfies those rules.

### Question 3

A repository has `existsByEmail` and `save`. How should you evaluate the requirement "never create two customers with the same email"?

**Suggested answer:** Do not merely chain the two calls. Examine uniqueness scope, email normalization, appropriate constraints or synchronization mechanisms, and error handling under concurrent requests.

### Question 4

A team wants a shared base repository with an atomic balance-update method. Is declaring the method on the interface sufficient?

**Suggested answer:** No. You must define success/failure conditions and atomic update mechanics per store, supply the corresponding implementations, and verify transaction and concurrency bounds.

### Question 5

The application already has `@LastModifiedBy`, yet a direct update path does not update the modifier. Which layer should you inspect?

**Suggested answer:** Inspect the module's auditing configuration, the principal provider, and the update operation's execution path. Determine whether that operation passes through the auditing trigger mechanism or must handle metadata another way.

Whenever reading or designing a repository, always tie each promise to the component responsible for fulfilling it: Commons defines abstractions, the module interprets and integrates, the store supplies persistence mechanics, and the application decides the business contract to uphold.
