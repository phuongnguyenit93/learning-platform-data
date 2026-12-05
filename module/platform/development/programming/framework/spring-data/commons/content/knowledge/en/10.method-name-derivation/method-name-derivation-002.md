# `find`, `read`, `get`, `query`, `search`, and `stream` Where Supported

## Lesson Objectives

A repository might use names like `findByEmail`, `readByEmail`, or `searchByEmail`. These names appear to suggest different behaviors, yet in the method name derivation mechanism, they belong to the same read-query prefix group. To understand a method accurately, you need to read its condition part, return type, and the capabilities of the storage module.

After this lesson, you will be able to:

- Identify the six common read-query prefixes in Spring Data.
- Separate the prefix, descriptive text, condition, and ordering in a method name.
- Explain why `get` does not automatically guarantee a result and `search` does not automatically enable full-text search.
- Distinguish the `stream` prefix from the `Stream<T>` return type and from reactive data streams.
- Use queries returning `Stream<T>` with proper resource management when supported by the store.

## 1. The Prefix Is One Part of the Parsed Name

Spring Data Commons provides the shared infrastructure for parsing query method names. For the read-query group, recognized prefixes include:

```text
find…By
read…By
get…By
query…By
search…By
stream…By
```

The `…` mark represents what can appear between the prefix and `By`, such as a descriptive word or a result-limiting keyword. It is not a character to write in the Java name.

Examples:

```java
List<Customer> findByTenantId(String tenantId);

List<Customer> readCustomersByTenantId(String tenantId);

List<Customer> searchTop10ByTenantIdOrderByCreatedAtDesc(String tenantId);
```

General structure:

```text
[prefix and subject] By [condition] [OrderBy and ordering]
```

For the name:

```text
searchTop10ByTenantIdAndActiveTrueOrderByCreatedAtDescIdDesc
```

it can be read as:

| Component | Role |
| --- | --- |
| `search` | Read-query prefix |
| `Top10` | Requests a maximum limit of ten results, when supported by the store |
| `By` | Begins the condition part |
| `TenantId` | Condition on the `tenantId` property |
| `AndActiveTrue` | Combines the condition `active = true` |
| `OrderByCreatedAtDescIdDesc` | Descending by `createdAt`, then by `id` |

Changing `search` to `find` in this example does not change the tenant condition, active status, limit, or ordering.

### Scope of This Lesson

The rules below apply when the method is actually implemented via name derivation. A repository also has CRUD methods from base interfaces, `default` methods, custom fragments, or queries declared using store mechanisms. For those cases, you must identify the source of the implementation before interpreting the name as a derived query.

## 2. Six Prefixes Belong to the Same Read-Query Group

Suppose the `Customer` domain has the model:

```text
Customer
├── id: Long
├── tenantId: String
├── email: String
├── lastName: String
├── active: boolean
└── createdAt: Instant
```

The following example illustrates six naming variants for the same condition:

```java
import java.util.List;

import org.springframework.data.repository.Repository;

interface CustomerRepository extends Repository<Customer, Long> {

    List<Customer> findByTenantIdAndActiveTrue(String tenantId);

    List<Customer> readByTenantIdAndActiveTrue(String tenantId);

    List<Customer> getByTenantIdAndActiveTrue(String tenantId);

    List<Customer> queryByTenantIdAndActiveTrue(String tenantId);

    List<Customer> searchByTenantIdAndActiveTrue(String tenantId);

    List<Customer> streamByTenantIdAndActiveTrue(String tenantId);
}
```

These are variants for comparing names; in application code, you normally only need to pick one name that satisfies the same contract. The domain must be mapped and the repository must be enabled by a suitable storage module.

For a store that supports these derived queries, the condition of all six methods is:

```text
 tenantId equals the passed argument
 AND active equals true
```

The last method still declares `List<Customer>`. The `stream` prefix does not automatically turn the return type into a Java `Stream`. Likewise, `get` does not automatically turn a list into a single object.

| Prefix | Meaning in Read Derived Queries | Misconception to Avoid |
| --- | --- | --- |
| `find` | Read results matching condition | Always finds only a single object |
| `read` | Read results matching condition | Automatically opens a read-only transaction or uses a data copy |
| `get` | Read results matching condition | Requires data to exist or creates a reference proxy |
| `query` | Read results matching condition | Automatically allows passing arbitrary SQL or JPQL |
| `search` | Read results matching condition | Automatically uses full-text search or relevance ranking |
| `stream` | Read results matching condition | Automatically guarantees a cursor, lazy processing, or fixed memory |

These prefixes help express names according to the development team's conventions. Characteristics such as pagination, return type, transactions, and streaming capability must come from the contract and actual implementation.

## 3. Read What Follows `By` for the Condition

Consider two methods:

```java
List<Customer> findByEmail(String email);

List<Customer> searchByEmail(String email);
```

When both are derived queries supported by the store, they express the exact same condition on `email`. The `search` prefix does not automatically add substring matching, accent-folding, or fuzzy matching.

If you want a different matching style, it must be expressed in the condition or via an appropriate query mechanism:

```java
List<Customer> findByEmailIgnoreCase(String email);

List<Customer> searchByLastNameContaining(String text);

List<Customer> readByCreatedAtAfter(Instant threshold);
```

These examples require importing `List` and `Instant` when placed in source code. They assume the store supports the relevant keywords and property types.

In these names:

- `IgnoreCase` requests case-insensitive comparison according to the store's capability.
- `Containing` requests a containment condition with semantics supported by the store.
- `After` expresses comparison after a point in time.

Details of collation, character handling, data types, and performance depend on the backend. A string condition with the same name does not guarantee that all databases handle Vietnamese characters identically.

### Descriptive Text Before `By`

In the name:

```java
List<Customer> readCustomersByTenantId(String tenantId);
```

`Customers` is descriptive text in the subject. The domain is determined by `Repository<Customer, Long>`, not switched to another data type just by adding a word to the method name.

Keywords with special meaning such as `Distinct`, `Top`, or `First` can affect the query when supported by the store. Therefore, you should not treat every word before `By` as free-form description.

## 4. The Return Type Defines the Result Contract

The read prefix and the return type are two separate dimensions to examine. For example:

```java
Optional<Customer> readByTenantIdAndEmail(
        String tenantId, String email);

List<Customer> getByTenantId(String tenantId);

Page<Customer> queryByTenantId(
        String tenantId, Pageable pageable);

Stream<Customer> findByTenantId(String tenantId);
```

These are illustrative options and require importing the corresponding Java and Commons types. Support for each type must be verified per store.

| Return Type | Primary Contract |
| --- | --- |
| `Optional<Customer>` | At most one result; absence of a result is represented by `Optional.empty()` |
| `List<Customer>` | A collection of results; does not include total page count |
| `Page<Customer>` | A page of data along with total result/page counts |
| `Slice<Customer>` | A slice of data with information on whether a next slice exists |
| `Stream<Customer>` | Allows consuming results via Java Stream, if supported by the store |

A method named `findBy...` can still return multiple results. A method named `getBy...` can still return `Optional`. The set of supported return types also depends on the store and whether the data access model is synchronous or reactive.

### `Optional` Does Not Automatically Limit to One Record

```java
Optional<Customer> getByTenantIdAndEmail(
        String tenantId, String email);
```

With a supported single-result contract, the method can return `Optional.empty()` when no data is found. The `get` prefix does not automatically require throwing a "not found" error.

If the data contains multiple matching customers, `Optional` does not arbitrarily pick one object to hide the duplication. The query mechanism may raise an incorrect result count error. If business rules require unique emails per tenant, an appropriate data constraint is needed in the backend.

Nullability rules applied to single-result return types can affect behavior when a result is missing. That is part of the method contract and related configuration, not a characteristic inferred solely from the `get` prefix.

## 5. `get` Does Not Mean Fetching a JPA Reference

In a derived query such as:

```java
Optional<Customer> getByTenantIdAndEmail(
        String tenantId, String email);
```

`get` is a read-query prefix. You cannot conclude that the method will create a proxy referencing an unloaded entity.

APIs like `JpaRepository.getReferenceById(...)` have their own JPA contract and implementation in the base repository. To understand them, read the API contract directly; do not mechanically apply derived query parsing rules just because the name starts with `get`.

Another case is `findById(...)` inherited from `CrudRepository`. This method has semantics reserved for the aggregate identifier and an implementation from the base repository. If the identifier property is not named `id`, you still cannot assume `findById` queries another business property that happens to be named `id`.

A sound analysis order is:

1. Determine whether the method comes from the base repository, a fragment, a `default` body, or the query method mechanism.
2. If it is a derived query, analyze the name structure and return type.
3. Cross-check against the storage module's capabilities.

This approach avoids attributing excessive meaning to a word at the start of a method name.

## 6. `search` Does Not Automatically Enable Full-Text Search

Consider the requirement to look up customers by email:

```java
List<Customer> searchByTenantIdAndEmail(
        String tenantId, String email);
```

The conditions here are tenant and email. The method does not automatically provide:

- Tokenization or linguistic analysis.
- Relevance-based result ranking.
- Approximate matching by character distance.
- Searching across all text fields simultaneously.
- Automatically creating or selecting a full-text index.

If the requirement calls for full-text search, use the features provided by the store, such as a dedicated search API, specialized annotations, declared queries, or custom fragments. The domain, index, and score mapping must also be designed accordingly.

Even a derived query with `Containing` does not automatically become full-text search. Finding a substring inside a property and performing full-text search are two requirements with different contracts.

A team can still choose the `search` prefix to express business intent. In that case, the implementation must actually fulfill the desired search contract; the method name merely helps readers understand intent.

## 7. `stream` and `Stream<T>` Must Be Examined Separately

Compare two declarations:

```java
List<Customer> streamByTenantId(String tenantId);

Stream<Customer> findByTenantId(String tenantId);
```

With a store supporting the corresponding contracts:

- The first method has return type `List`.
- The second method gives the caller a Java `Stream`.

The naming can be surprising, so application code should pick names consistent with the contract. Even so, what determines the type the caller receives is still the Java signature and store capability.

A more readable name for a streaming query is:

```java
Stream<Customer> streamByTenantIdAndActiveTrue(String tenantId);
```

### 7.1. Three Layers of Streaming Meaning

| Layer | Question to Answer |
| --- | --- |
| Method name | Does the parser recognize the `stream…By` prefix? |
| Java contract | Does the method return `java.util.stream.Stream<T>`? |
| Backend execution | How do the store, provider, and driver stream data, hold cursors, or buffer? |

Having the parser accept the name is not enough to assert that the store supports the return type. Having return type `Stream` is also not enough to assert that the entire process uses constant memory.

Execution mechanics can be affected by the provider, driver, fetch size, transactions, entity mapping, and how the application consumes results. With JPA, the persistence context may also retain entities that have been read.

### 7.2. Calling `.stream()` on a List

```java
List<Customer> customers = repository.findByTenantId(tenantId);
Stream<Customer> stream = customers.stream();
```

The list was already fetched before the stream was created. The stream here processes an already existing Java collection; it does not turn the preceding query into an incremental database read.

If the goal is to process a large dataset, you need to pick the right data access contract from the beginning, then verify how the backend executes it.

### 7.3. Java Stream and Reactive Stream

`java.util.stream.Stream<T>` does not automatically have reactive contracts, backpressure, or non-blocking database access. Reactive modules use appropriate abstractions and infrastructure, such as publishers or reactive types supported by the module.

You cannot turn a synchronous repository into a reactive one by changing `find` to `stream`. Similarly, calling `parallel()` on a data stream that may be tied to a cursor or persistence context is not a default way to speed things up; you must respect the usage constraints of the underlying resource.

## 8. JPA Example: Consuming a Stream Within a Valid Resource Scope

This section specifically illustrates a Spring Data JPA application that supports queries returning `Stream`. It does not establish a single transaction rule for all stores.

Repository:

```java
import java.util.stream.Stream;

import org.springframework.data.repository.Repository;

interface CustomerRepository extends Repository<Customer, Long> {

    Stream<Customer> streamByTenantIdAndActiveTrue(String tenantId);
}
```

Service:

```java
import java.util.function.Consumer;
import java.util.stream.Stream;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerExportService {

    private final CustomerRepository repository;

    public CustomerExportService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public void exportActiveCustomers(
            String tenantId, Consumer<Customer> sink) {

        try (Stream<Customer> customers =
                     repository.streamByTenantIdAndActiveTrue(tenantId)) {
            customers.forEach(sink);
        }
    }
}
```

The example assumes entities, connections, repository scanning, and the JPA transaction manager are already configured. `sink` is the action handling each customer, such as writing a report line.

Important details:

1. Calling the service must go through Spring's transaction mechanism for the annotation to take effect per application configuration.
2. Stream consumption happens inside an appropriate transaction scope.
3. `try-with-resources` closes the stream when processing finishes or when an exception occurs.
4. Do not return the stream outside for the caller to consume after the transaction has ended.

A terminal operation like `forEach` does not replace the obligation to close a stream that may be holding datastore resources. `try-with-resources` makes that lifecycle explicit.

### 8.1. `readOnly = true` Does Not Come from the `read` Prefix

The transaction annotation appears on the service because the example needs to manage data reading. Renaming the repository method from `streamBy...` to `readBy...` does not generate this annotation or start a transaction automatically.

`readOnly = true` should also not be understood as an authorization mechanism forbidding all write operations in every configuration. The exact effects of the transaction and read optimizations depend on the data access technology.

### 8.2. Streaming Requires Observation in a Real Environment

When exporting large amounts of data, consider:

- How long the transaction and connection are held.
- How the driver fetches and buffers data.
- The data size of each object and state retained by the persistence context.
- The processing speed of the data sink.
- Resource cleanup when processing is canceled or throws an exception.

If an export job runs for a long time, pagination or store-supported scrolling mechanisms may fit better than a long-held transaction. The choice should be based on data consistency requirements, backend capabilities, and resource lifecycle.

## 9. Pagination, Limits, and Ordering Are Not Decided by the Prefix

Example returning a page:

```java
Page<Customer> readByTenantIdAndActiveTrue(
        String tenantId, Pageable pageable);
```

Example fetching only the first few results:

```java
List<Customer> searchTop10ByTenantIdAndActiveTrueOrderByCreatedAtDescIdDesc(
        String tenantId);
```

Example accepting dynamic ordering:

```java
List<Customer> queryByTenantIdAndActiveTrue(
        String tenantId, Sort sort);
```

The examples require importing `Page`, `Pageable`, `Sort`, and `List` as appropriate. Each contract must be supported by the store.

| Need | Part Expressing the Need |
| --- | --- |
| Filter by tenant | `TenantId` in the condition |
| Only active customers | `ActiveTrue` in the condition |
| Fetch at most ten results | `Top10` in the subject |
| Return paged data | `Pageable` and the corresponding return type |
| Need total page count | `Page` contract, usually with extra cost to determine the total |
| Need to know if next slice exists | `Slice` contract, if supported by the store |
| Fixed ordering | `OrderBy...` in the name |
| Ordering varying per request | `Sort` parameter or ordering in `Pageable` |

`Pageable` and `Sort` are special parameters. You do not add a fake condition like `AndPageable` to ask Spring Data to handle pagination.

When multiple records share the same creation timestamp, a secondary key like `id` makes the order deterministic. Pagination can still be affected by data changing between reads; a read-query prefix does not automatically create a data snapshot.

## 10. Understanding "Where Supported" Properly

Whether a method can be used must be examined across multiple layers:

```mermaid
flowchart TD
    A[Method name belongs to read-query group] --> B[Parser understands name structure]
    B --> C[Store supports conditions and properties]
    C --> D[Store supports return type and special parameters]
    D --> E[Appropriate mapping and repository configuration]
    E --> F[Backend executes with real resources and data]
```

Each layer can produce a different kind of error or limitation.

### 10.1. Commons Layer

Commons provides shared abstractions, name-parsing infrastructure, and query method metadata. Having the name `streamBy...` recognized at this layer is not a guarantee that every store has a corresponding repository streaming mechanism.

### 10.2. Storage Module Layer

The module decides how conditions translate into queries, how results are mapped, and which return types are supported. A synchronous module and a reactive module do not share the same contract merely because both use names starting with `find`.

A nested property might require a join in a relational model, whereas a document store accesses it differently. Keywords, mappings, and path depth must also be checked against the module.

### 10.3. Backend and Driver Layer

The backend determines aspects like string comparison, indexing, query limits, and execution plans. The driver, provider, and configuration affect incremental fetching or buffering.

Therefore, when switching from one store to another, re-check:

1. Are the keywords in the name supported?
2. Are the property types and mappings appropriate?
3. Is the return type supported?
4. Are transactions or resource closing required?
5. Does the actual query meet the desired performance and semantics?

Keeping the same Java interface does not automatically guarantee that the answers above stay the same.

## 11. Naming Conventions in a Project

The team should choose a convention that helps readers predict the contract accurately. One convention might be:

| Situation | Naming Choice |
| --- | --- |
| Standard read derived query | `findBy...` |
| Query method returning Java Stream | `streamBy...` |
| Domain-phrased read API | `read...By...`, if used consistently |
| Search with specialized logic | Domain-expressive name and matching implementation |

This is a project convention, not a requirement that Spring Data only accepts one phrasing. Variants like `read`, `get`, `query`, and `search` can still be used when the contract is clear.

Avoid declaring six methods that differ only in prefix while having the same return type and condition if they serve no distinct purpose. Having more names increases API surface and maintenance work without adding behavior.

If you need to rename a method, keep or intentionally update the contract explicitly: conditions, return type, ordering, limits, and resource management. Renaming a method that returns `List` to `streamBy...` while keeping the return type unchanged will not achieve the goal of reading a large dataset incrementally.

## 12. Common Mistakes and What to Check

| Symptom or Expectation | What to Check |
| --- | --- |
| `searchByEmail` does not fuzzy-match | The condition is still the email property; check the search mechanism needed |
| `getBy...` returns `Optional.empty()` | This can be valid behavior of the return type, not a prefix bug |
| `readBy...` still lacks a required transaction | The name does not configure transactions; check the service layer and store |
| `streamBy...` returns a large list | Check whether the return type is still `List` |
| Repository rejects the `Stream` type | Check support level of the module and repository type |
| Stream errors when read after service returns | Check transaction lifecycle, connection lifecycle, and consumption timing |
| Number of connections in use grows after many reads | Check stream closing and exception-handling paths |
| Using `Stream` yet memory still grows | Check buffering, persistence context, result-accumulating operations, and driver |
| Name is parsed but property does not exist | Cross-check what follows `By` against the domain, not just the prefix |
| Method has the right name but runs slowly | Inspect the actual query, indexes, data volume, and total-count cost |

Some errors are caught at repository startup; others appear only at execution time or after resources have been closed. Do not merely check that a method name is accepted and conclude the entire contract is sound.

For streaming, verify both normal processing and cases where the consumer throws an exception. For tenant queries, have data across multiple tenants to catch missing scope conditions. For single results, test both zero results and multiple results to clarify the contract.

## 13. Self-Check Exercises

### Exercise 1: Compare Prefixes

```java
List<Customer> findByTenantIdAndActiveTrue(String tenantId);
List<Customer> searchByTenantIdAndActiveTrue(String tenantId);
```

If both are derived queries supported by the store, does the second method automatically perform full-text search?

**Answer Hint:** No. They have the same tenant and active-status conditions. The `search` prefix belongs to the read-query group and does not add full-text search mechanisms.

### Exercise 2: Reading the Missing-Data Contract

```java
Optional<Customer> getByTenantIdAndEmail(
        String tenantId, String email);
```

Can you rely on the word `get` to require always returning a customer or throwing an error when absent?

**Answer Hint:** No. With a supported `Optional` contract, no result is represented by `Optional.empty()`. If business logic wants an error, the business layer can convert the absent state into an appropriate exception.

### Exercise 3: Spotting Assumed Streaming

```java
List<Customer> streamByTenantId(String tenantId);
```

Does this method automatically guarantee cursor-based reading and low memory usage?

**Answer Hint:** No. The return type is still `List`. Even when switching to `Stream`, you still must confirm the capabilities of the store, provider, driver, and resource management.

### Exercise 4: Finding a Lifecycle Bug

A JPA service opens a transaction, obtains `Stream<Customer>`, returns the stream to a controller, and ends the transaction. Only then does the controller start iterating over the data. What is the problem?

**Answer Hint:** The stream may still need resources tied to the ended transaction. You should consume and close the stream within a valid resource scope, or design an export mechanism with an explicitly managed lifecycle.

### Exercise 5: Changing the Prefix to Improve Performance

A `findByTenantIdAndLastName(...)` query runs slowly. Is renaming it to `queryByTenantIdAndLastName(...)` an optimization?

**Answer Hint:** There is no basis to expect faster execution just from changing the prefix. You need to inspect the generated query, indexes, result count, return type, and backend execution.

## Key Takeaways

- `find`, `read`, `get`, `query`, `search`, and `stream` belong to the read-query prefix group in Commons name parsing.
- Conditions lie in the part after `By`; limits, ordering, parameters, and return type further define the contract.
- `get` does not automatically create a JPA reference or require data to exist; `search` does not automatically trigger full-text search.
- The `stream` prefix and the `Stream<T>` type are two distinct pieces of information. Actual streaming also depends on the store, provider, driver, and resource lifecycle.
- Choose a consistent naming convention, then verify the capabilities of the specific storage module rather than inferring behavior solely from English words.
