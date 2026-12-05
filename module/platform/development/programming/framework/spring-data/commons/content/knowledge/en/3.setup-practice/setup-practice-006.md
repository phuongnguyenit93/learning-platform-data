# Design Examples Independent of Database Configuration Details

A Spring Data Commons practice exercise should help learners recognize the abstractions being used before they have to wrestle with connection URLs, database accounts, migrations, or driver settings. If every example starts by booting an entire application, environment configuration errors can obscure what needs to be learned about repositories, pagination, sorting, or result shapes.

The approach in this lesson is to build a customer lookup example with a fixed dataset, a clear data access boundary, and tests that run with plain Java and Commons types. Afterward, an adapter backed by a real store can be plugged in behind that boundary.

The example still deliberately depends on Spring Data Commons to use `Page`, `PageImpl`, `PageRequest`, `Pageable`, and `Sort`. Independence here means independence from **the configuration and implementation details of a specific database**, not removing all Spring Data dependencies.

## 1. Learning Objectives

After this lesson, you will be able to:

- Select a small business slice with verifiable inputs and outcomes.
- Decouple the example's model from a store's entity or document mapping.
- Use constructor injection to swap data sources without changing application logic.
- Construct a fixture with deterministic ordering and result counts to learn pagination and sorting.
- Distinguish what can be verified with in-memory data from what must be verified against a real store.
- Expand the example toward CRUD, derived queries, projections, Query by Example, or auditing without mixing all configuration into a single class.

## 2. Choose a Requirement That Is Small and Explicit

The example serves this requirement:

> List active customers page by page, sorted by name ascending, using ID ascending to break ties among customers with the same name. Each result only needs ID and name.

Conventions for the practice exercise:

| Element | Convention |
| --- | --- |
| Page index | Zero-based (`0`) |
| Page size | From `1` to `50` |
| Condition | Include only customers with `active = true` |
| Ordering | `name ASC`, then `id ASC` |
| Result | `Page<CustomerCard>` |
| Page beyond available data | Empty content, still preserving the appropriate total info |
| Invalid input | Fail before calling the data source |

The exercise fixes the ordering rather than accepting arbitrary sort field names from callers. This choice reduces the number of moving parts in a first practice run. Once the main flow is clear, you can add a sort contract with an allowlist of permitted fields.

Fixtures use simple names like `An`, `Binh`, `Dung` and uniform-length IDs. That makes ordering easy to predict while reading the lesson. When extending to accented Vietnamese characters, case sensitivity, or `null` values, you must define additional comparison rules and verify against the store's collation.

## 3. Split the Example Into Four Components

```text
Tests or caller
        |
        v
CustomerCatalog
  - validate input
  - create Pageable
  - map results to CustomerCard
        |
        v
CustomerReader
  - contract for reading active customers
        |
        +-- InMemoryCustomerReader for standalone practice
        |
        +-- Real store adapter during integration
```

Role of each part:

| Component | Responsible For | Does Not Need to Know |
| --- | --- | --- |
| `Customer` | Customer data used in the example | Tables, collections, datasources, repository factories |
| `CustomerReader` | Read contract chosen by the application | URLs, passwords, drivers, and query representation |
| `CustomerCatalog` | Paging rules and returned data shape | Entity mapping or store access APIs |
| `InMemoryCustomerReader` | Providing fixed data within the exercise scope | Database configuration and transactions |

`CustomerReader` is an application-defined interface, not a repository implemented automatically by Spring Data. It lets you swap the data source for the exercise behind a small contract.

When adding a real store, the adapter can use a Spring Data-created repository internally. The two interfaces have distinct roles: one describes the application's need, while the other is the integration point with the storage technology.

## 4. Minimal Dependencies and Code Organization

The standalone practice portion requires:

- Java supporting `record` syntax and the Java APIs used in the example.
- `spring-data-commons` matching the project's compatible version set.
- JUnit Jupiter if running the illustrative tests.

You do not need to create an application context to instantiate the objects below. No datasource is needed because no execution path calls a store.

If dependency management already supplies versions, the Maven dependencies section may look like:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-commons</artifactId>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This is a configuration fragment, not a full build file. The compiler, test runner, and library versions must be configured appropriately for your project. In an application already using a data starter, Commons may already arrive transitively; share a single source of version management.

In the Java snippets below, each public type resides in its own file matching the type name inside the same illustrative package. Tests also live in that package. Filenames in this lesson are suggestions for organizing code when practicing on your own.

## 5. Define Data Without Attaching Store Mappings

### 5.1. Customer Model

```java
import java.util.Objects;

public record Customer(String id, String name, boolean active) {
    public Customer {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(name, "name");
    }
}
```

IDs are supplied directly by the fixture. The example makes no assumption that every store generates IDs via the same mechanism.

The model also carries no JPA or MongoDB annotations. This is a data type for the exercise's needs, not a promise that this record can be used verbatim as an entity across every persistence technology.

When integrating, you can create a separate entity or document and convert to `Customer`. This separation keeps details like provider constructors, column names, collection names, or version metadata from leaking into learning pagination.

### 5.2. Result Type for Callers

```java
public record CustomerCard(String id, String name) {
}
```

`CustomerCard` contains only the data that the listing operation needs to return. Creating this type keeps the output contract explicit.

However, converting `Customer` into `CustomerCard` in memory does not prove that a store query reads only two fields. That is an application-layer result transformation. Repository-level projection is a different mechanism requiring module support and verification during integration.

## 6. Define a Small Read Contract

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface CustomerReader {
    Page<Customer> findActive(Pageable pageable);
}
```

The contract within this exercise's scope is:

- Return only active customers.
- Accept a page request with a valid size.
- Support the `name ASC`, `id ASC` ordering chosen for the exercise.
- Return page content along with the total number of matching customers.
- When there are no results, return a page with empty content.

The interface uses `Pageable` and `Page` to practice Commons directly. If an application requires independence even from the paging library, it can define its own request and result types. In this lesson, depending on Commons is an intentional choice.

Do not make `CustomerReader` extend all of `CrudRepository` when only one read operation is needed. Doing so would force the practice implementation to supply many unrelated methods and could create the false impression that it faithfully simulates a real repository's full semantics.

## 7. Write Application Logic Using Constructor Injection

```java
import java.util.Objects;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

public final class CustomerCatalog {
    private final CustomerReader reader;

    public CustomerCatalog(CustomerReader reader) {
        this.reader = Objects.requireNonNull(reader, "reader");
    }

    public Page<CustomerCard> listActive(int page, int size) {
        if (page < 0) {
            throw new IllegalArgumentException("page must be >= 0");
        }
        if (size < 1 || size > 50) {
            throw new IllegalArgumentException("size must be between 1 and 50");
        }

        Sort order = Sort.by(
                Sort.Order.asc("name"),
                Sort.Order.asc("id"));

        Pageable pageable = PageRequest.of(page, size, order);

        return reader.findActive(pageable)
                .map(customer -> new CustomerCard(
                        customer.id(), customer.name()));
    }
}
```

Three points worth observing here:

1. Input validation happens before reading data.
2. `PageRequest` carries the page number, size, and ordering chosen by the application.
3. `Page.map` converts content to another type while preserving the result's pagination metadata.

The constructor accepts `CustomerReader`, so tests can supply an in-memory implementation. When integrating a store, the wiring code simply supplies a different adapter.

The class does not need `@Service` to work. In a Spring application, it can be registered as a bean through appropriate configuration. Testability of the logic does not depend on using a container to instantiate the object.

## 8. Create an In-Memory Implementation Scoped to the Exercise

```java
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

public final class InMemoryCustomerReader implements CustomerReader {
    private static final Sort SUPPORTED_ORDER = Sort.by(
            Sort.Order.asc("name"),
            Sort.Order.asc("id"));

    private final List<Customer> customers;

    public InMemoryCustomerReader(List<Customer> customers) {
        this.customers = List.copyOf(customers);
    }

    @Override
    public Page<Customer> findActive(Pageable pageable) {
        Objects.requireNonNull(pageable, "pageable");
        if (pageable.isUnpaged()) {
            throw new IllegalArgumentException("paged request required");
        }
        if (!SUPPORTED_ORDER.equals(pageable.getSort())) {
            throw new IllegalArgumentException("unsupported sort");
        }

        List<Customer> matches = customers.stream()
                .filter(Customer::active)
                .sorted(Comparator.comparing(Customer::name)
                        .thenComparing(Customer::id))
                .toList();

        long offset = pageable.getOffset();
        int from = (int) Math.min(offset, (long) matches.size());
        int to = (int) Math.min(
                (long) from + pageable.getPageSize(),
                (long) matches.size());

        List<Customer> content = List.copyOf(matches.subList(from, to));
        return new PageImpl<>(content, pageable, matches.size());
    }
}
```

### 8.1. Why Filter Before Paginating?

Both page content and total count must originate from the set of active customers. If you slice the page first and filter afterward, a page may end up with fewer elements than expected and the total count will no longer reflect the actual query.

The right order for this illustrative implementation is:

```text
Source data
    -> filter active
    -> sort by name, id
    -> compute page position
    -> extract page content
    -> create Page with total matching the condition
```

### 8.2. Why Not Rely on Source List Order?

If the fixture happens to already be in the desired order, an implementation that forgets to sort could still pass simple tests. The exercise uses a fixture whose input order differs from the expected output order, along with two customers sharing the same name to test the secondary ID key.

The secondary key makes ordering deterministic when names collide. It does not create a consistent snapshot across multiple reads in a system undergoing concurrent updates.

### 8.3. Why Does the Implementation Reject Other Sorts?

The implementation only covers a small set of behaviors. If it accepted any `Sort` and ignored it, tests could pass even though the application requested an ordering the data source never performed.

Rejecting out-of-scope requests keeps boundaries visible. When another ordering is needed, add it explicitly to both the contract and the implementation.

### 8.4. Handling a Page Beyond Available Data

`Pageable.getOffset()` returns a `long`. The example caps the offset at the list size before casting to `int`, matching `List` indexing.

If the offset exceeds the number of results, `from` and `to` both equal the size of the matching list. Page content is empty, while the total still comes from `matches.size()`.

Do not use the count of elements on the single page as `total`. On a page with two elements out of four total results, `total = 2` breaks pagination navigation metadata.

## 9. Create a Fixture With Verifiable Results

Use the following data:

| ID | Name | Active |
| --- | --- | --- |
| `c-001` | `Binh` | Yes |
| `c-002` | `An` | Yes |
| `c-003` | `Chi` | No |
| `c-004` | `An` | Yes |
| `c-005` | `Dung` | Yes |

After filtering and sorting, the expected order is:

```text
c-002 An
c-004 An
c-001 Binh
c-005 Dung
```

With page size `2`:

| Page | Content | Total Elements | Total Pages | Has Next Page |
| --- | --- | --- | --- | --- |
| `0` | `c-002`, `c-004` | `4` | `2` | Yes |
| `1` | `c-001`, `c-005` | `4` | `2` | No |
| `2` | Empty | `4` | `2` | No |

This fixture simultaneously exposes common bugs: forgetting to filter by status, forgetting to sort, forgetting the secondary key, and using page size instead of total count.

Do not generate random IDs or read system time for an example that does not need them. Fixed data lets learners deduce the results before running the code.

## 10. Test Without Starting Spring or a Database

The following tests use JUnit Jupiter and instantiate objects directly:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Page;

class CustomerCatalogTest {
    private CustomerCatalog catalog() {
        List<Customer> fixture = List.of(
                new Customer("c-001", "Binh", true),
                new Customer("c-002", "An", true),
                new Customer("c-003", "Chi", false),
                new Customer("c-004", "An", true),
                new Customer("c-005", "Dung", true));

        return new CustomerCatalog(new InMemoryCustomerReader(fixture));
    }

    @Test
    void listsActiveCustomersInStablePages() {
        CustomerCatalog catalog = catalog();

        Page<CustomerCard> first = catalog.listActive(0, 2);
        Page<CustomerCard> second = catalog.listActive(1, 2);

        assertEquals(List.of(
                new CustomerCard("c-002", "An"),
                new CustomerCard("c-004", "An")), first.getContent());
        assertEquals(4L, first.getTotalElements());
        assertEquals(2, first.getTotalPages());
        assertTrue(first.hasNext());

        assertEquals(List.of(
                new CustomerCard("c-001", "Binh"),
                new CustomerCard("c-005", "Dung")), second.getContent());
        assertEquals(4L, second.getTotalElements());
        assertFalse(second.hasNext());
    }

    @Test
    void returnsEmptyContentBeyondTheLastPage() {
        Page<CustomerCard> result = catalog().listActive(2, 2);

        assertTrue(result.getContent().isEmpty());
        assertEquals(4L, result.getTotalElements());
        assertEquals(2, result.getTotalPages());
        assertFalse(result.hasNext());
    }

    @Test
    void rejectsInvalidInputBeforeReadingData() {
        CustomerReader unexpectedRead = pageable -> {
            throw new AssertionError("reader must not be called");
        };
        CustomerCatalog catalog = new CustomerCatalog(unexpectedRead);

        assertThrows(IllegalArgumentException.class,
                () -> catalog.listActive(-1, 2));
        assertThrows(IllegalArgumentException.class,
                () -> catalog.listActive(0, 0));
        assertThrows(IllegalArgumentException.class,
                () -> catalog.listActive(0, 51));
    }
}
```

These tests verify outcomes observable by the caller: filtering, ordering, pagination, output shape, and invalid input handling. They do not need to assert internal calls or constructor details.

The last test intentionally fails if the reader is invoked. That verifies the rule that invalid input must be rejected before accessing data, rather than merely checking that some exception is thrown.

There is no `@SpringBootTest` or repository-enabling annotation because objects are instantiated directly. If you boot the full application context in another exercise, application auto-configurations might still require a datasource. That is a different initialization scope from the current exercise.

## 11. What an In-Memory Implementation Does Not Prove

The implementation above is a mock data source with limited behavior. It is neither a Spring Data store module nor a full database simulator.

| Aspect to Learn or Test | What the Standalone Exercise Covers | What Must Still Be Verified on a Real Store |
| --- | --- | --- |
| Pagination | Demonstrates page number, size, total, and expected content | Paged queries, count strategy, offset cost |
| Sorting | Produces deterministic order for the fixture | Collation, `null` handling, indexes, and property name mapping |
| Derived queries | Expresses the need to find active customers | Parser, metadata, operators, and module-generated queries |
| Projection | Transforms the model into `CustomerCard` | Repository-level projection and reduced data reads |
| Query by Example | Can test how the app builds probes and matchers | Module support and how the store executes matching |
| Auditing | Can test application rules if passing a clock/actor source | Configuration, callbacks, metadata, and module write paths |
| Transactions, locking | No corresponding mechanism implemented | Transaction manager, rollback, versions, and contention |
| Mapping | Uses ready-made Java objects | Constructors, converters, entities/documents, and real stored data |

For instance, `.filter(Customer::active)` does not go through derived query parsing. It does not prove that a repository method named `findByActiveTrue` will be recognized properly by a module.

Likewise, `PageImpl` returning an exact total in memory reveals nothing about how many queries a store will issue or how fast the count query will run.

## 12. Plug In a Real Store Adapter Without Changing Application Code

When ready to practice integration, keep `CustomerCatalog` and `CustomerReader` unchanged, and add an adapter:

```text
CustomerCatalog
    -> CustomerReader
        -> store adapter
            -> Spring Data-created repository
                -> mapped entity or document
                    -> driver and data store
```

The adapter is responsible for:

1. Calling the read operation supported by the real repository.
2. Mapping property names used in pagination/sorting if the persistence model differs from the application model.
3. Converting persistence results to `Customer`.
4. Preserving required pagination metadata.
5. Honoring or explicitly surfacing limitations of the chosen contract.

For example, the adapter's repository can declare `findByActiveTrue(Pageable pageable)` if the module supports that derived query and return type. The underlying entity or document holds properties matching the module's mapping.

Do not attach annotations from multiple stores onto a single type just to create the illusion of automatic portability. A shared model may work in a few cases, but it does not replace evaluating each technology's mapping requirements.

### 12.1. Keep Connection Settings at the Integration Boundary

The following details belong to environment wiring:

- Store module and driver dependencies.
- URL, database name, or schema.
- Environment-specific credential sources.
- Repository scanning and mapping.
- Migrations, indexes, and seed data.
- Transaction manager or specialized infrastructure if used.

They do not need to appear in the signature of `listActive` or the constructor of `CustomerCatalog`. The code constructing the adapter and repository is responsible for supplying these details.

In a Spring application, bean selection configuration can use profiles or an appropriate configuration mechanism. Be explicit about which bean runs in which environment; do not let a fake source accidentally get wired into a path that requires real data.

### 12.2. Keep the Fixture and Business Expectations When Integrating

You can load the same sample data into the store and re-verify expectations for filtering, page content, and ordering. This checks the application contract across both the fake source and the adapter.

However, matching a few fixtures does not prove two sources are equivalent across all data. Cases involving collation, `null` values, timestamps, concurrency, or query limits must be added according to real requirements.

## 13. Expand the Example Toward Each Commons Topic

### 13.1. Adding CRUD

If a follow-up exercise needs to create customers, explicitly define the write contract: who assigns the ID, what determines a new record, what state the return value carries, and how duplicate data errors are handled.

An in-memory `Map` can test application rules, but it does not automatically represent the semantics of `save`, merge, unique constraints, or optimistic locking. When an adapter uses a repository's `save`, callers should use the entity returned by that operation as defined by the contract.

Do not implement a batch of unused write methods just to make an interface look like a full repository.

### 13.2. Adding Projections

Currently `CustomerCard` is constructed after reading `Customer`. If the goal shifts to learning repository projections, create an adapter version using a projection type supported by the module, then compare the outputs.

Separate the question "which fields must the API return?" from "does the store reduce the amount of data read?" The first belongs to the application contract; the second requires inspecting executed queries and the implementation.

### 13.3. Adding Query by Example

You can add customer filtering with a probe and `ExampleMatcher` in a separate lesson. Standalone tests confirm which fields the application selects, which it ignores, and how the matcher is configured.

Having an Example actually locate matching data still requires a repository supporting `QueryByExampleExecutor` and corresponding match operations. Do not write a Java filter and call it a complete implementation of Query by Example across stores.

### 13.4. Adding Auditing and Time

If application logic needs the current time, you can inject a `Clock` into the class using time. Tests pass a fixed `Clock` so results are predictable.

That is a technique for testing application time logic. It differs from Spring Data modules automatically populating `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, or `@LastModifiedBy`.

When studying Spring Data auditing, you must add auditing configuration, an appropriate time/actor source, and a real write path passing through the module's mechanism. Pre-populating timestamps in a fixture does not prove auditing callbacks work.

## 14. Common Design Mistakes

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| Starting with the full application context | Environment errors obscure learning abstractions | Instantiate logic directly without a container |
| Putting URLs and credentials in services | Application logic tightly couples to the environment | Move configuration to adapter wiring |
| Fake source always returns one pre-sorted list | Missing filter, sort, or page logic goes undetected | Use fixtures with inactive records, duplicate names, and unsorted input |
| Paginating before filtering | Content and totals violate the query contract | Compute the matching set before slicing pages |
| Using page size as total count | Broken page navigation | Compute total from the dataset matching the condition |
| Accepting `Sort` and ignoring it | Tests give false confidence about ordering | Implement or explicitly reject unsupported sort orders |
| Using random data for fixed assertions | Results are hard to reproduce and explain | Use fixed IDs, names, and timestamps where appropriate |
| Treating an in-memory source as a real repository | Wrong inferences about queries, transactions, or auditing | Scope conclusions and add feature-specific integration tests |
| Using an application DTO as an entity across all stores | Constructor or mapping limitations arise | Evaluate mapping and separate persistence models when needed |

## 15. Self-Check Exercises

### Exercise 1: Dataset With No Active Customers

Create a fixture containing only inactive customers. Predict the content, total elements, and total pages of the first page result. Verify that these values come from the matching subset rather than the initial record count.

### Exercise 2: Swap ID Order of Two Same-Named Customers

Swap the positions of the two `An` records in the source list. Expected results should still start with `c-002`, followed by `c-004`. If results change according to input order, check the secondary sort key.

### Exercise 3: Distinguish DTO Conversion From Repository Projection

Explain why `Page.map` produces `CustomerCard` yet does not prove the store reads only `id` and `name`. State one additional piece of evidence needed when the adapter switches to a repository-level projection.

### Exercise 4: Add a Store Type

Sketch a new adapter without modifying `CustomerCatalog`. List which mappings, dependencies, and settings belong to the adapter or wiring layer. Identify which expectations can be verified against the fixture and which need additional data or environment setup.

### Exercise 5: Check Conclusion Boundaries

Suppose all standalone tests pass. Which of the following can you conclude?

- Invalid page sizes are rejected before reading data.
- The store uses an optimal index for `name` and `id`.
- `CustomerCard` contains accurate content for the fixture.
- Store auditing automatically populates the modifier.
- The repository factory successfully parses every derived query in the application.

**Answer hint:** The illustrated tests substantiate input validation rules and `CustomerCard` contents against the fixture. Indexes, auditing, and derived query creation are not on their execution path; those must be verified through the corresponding adapter and module.