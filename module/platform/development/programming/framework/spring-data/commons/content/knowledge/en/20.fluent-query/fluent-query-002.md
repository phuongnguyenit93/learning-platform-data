# FetchableFluentQuery for Synchronous APIs

`FluentQuery.FetchableFluentQuery<T>` is a Spring Data Commons abstraction for configuring how query results are retrieved in a synchronous API. It combines options such as sorting, result type, the set of properties to fetch, and a terminal operation like `one()`, `all()`, or `page(...)`.

A typical entry point is the `findBy(...)` method on `QueryByExampleExecutor`. The probe and `ExampleMatcher` describe what data to search for; the callback receives a `FetchableFluentQuery` to decide in what form to retrieve the data. Each Spring Data store implementation translates those choices into an actual query.

This lesson focuses on the synchronous API, the semantics of each result shape, and how to maintain a clear boundary between the common abstraction and store-specific capabilities.

## 1. What Do “Fetchable” and “Synchronous” Mean?

A fluent query lets you chain options before retrieving results:

```java
List<Customer> customers = repository.findBy(
    example,
    query -> query
        .sortBy(Sort.by("fullName").ascending())
        .all()
);
```

In this snippet:

- `example` describes the QBE criteria.
- `query` is the fluent query provided by the repository implementation to the callback.
- `sortBy(...)` adds a sorting requirement.
- `all()` retrieves the result list and determines the callback's return type.

The synchronous API returns values such as `List<T>`, `Optional<T>`, `Page<T>`, `long`, and `boolean`. It does not return `Mono<T>` or `Flux<T>` like a reactive API. Calling this method inside a reactive application does not automatically make the data-access operation non-blocking.

Specifically, `stream()` returns a Java `Stream<T>`. A stream can be consumed incrementally and may hold store resources; returning a `Stream` is not equivalent to reactive streaming, nor does it guarantee constant memory usage.

## 2. The Callback Contract of `findBy`

The method on `QueryByExampleExecutor<T>` has the form:

```java
<S extends T, R> R findBy(
    Example<S> example,
    Function<FluentQuery.FetchableFluentQuery<S>, R> queryFunction
);
```

The related types belong to these packages:

```java
import java.util.function.Function;

import org.springframework.data.domain.Example;
import org.springframework.data.repository.query.FluentQuery;
import org.springframework.data.repository.query.QueryByExampleExecutor;
```

`S` is the domain type of the probe, and `R` is the result type returned by the callback. Therefore, the same `Example<Customer>` can be used to obtain multiple result shapes:

```java
List<Customer> rows = repository.findBy(example, query -> query.all());

Optional<Customer> first = repository.findBy(
    example,
    query -> query.sortBy(Sort.by("id").ascending()).first()
);

long total = repository.findBy(example, query -> query.count());

boolean present = repository.findBy(example, query -> query.exists());
```

In these snippets, you need to import `List` and `Optional` from `java.util`, and `Sort` from `org.springframework.data.domain`.

### Do Not Construct or Retain the Fluent Query for Later Use

Applications normally do not instantiate `FetchableFluentQuery` directly. The repository creates an implementation bound to the current query and passes it into the callback.

The callback must finish choosing configuration and invoking a fetch operation within the scope of `findBy(...)`. Do not return the query builder itself:

```java
// Incorrect usage: letting the fluent query escape the callback.
var query = repository.findBy(example, fluent -> fluent);
```

Similarly, do not assign `fluent` to a field to reuse after `findBy` has finished. Do not rely on a specific exception type for this misuse across all stores; adhere to the lifecycle defined by the API.

You can reuse a configuration-and-fetch function, but each invocation must receive the fresh query supplied by the repository. Do not reuse a query instance from an earlier call.

## 3. Preparing a Synchronous QBE Example

### 3.1. Illustrative Model

Suppose we have a `Customer` model with the following properties:

```java
public class Customer {

    private String id;
    private String fullName;
    private String email;
    private Boolean active;

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public Boolean getActive() { return active; }
    public void setActive(Boolean active) { this.active = active; }
}
```

This is a model used to illustrate the common abstraction. In real integration, you must add mapping, identifiers, and store-specific requirements. A Java class does not automatically become a valid JPA entity or document merely by being used as a probe.

The repository uses the Commons abstractions:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerRepository
        extends CrudRepository<Customer, String>,
                QueryByExampleExecutor<Customer> {
}
```

The chosen store and implementation must support QBE along with the fluent operations used. Merely adding an interface to the declaration does not automatically supply an implementation for an unsupported store.

### 3.2. Building the Search Criteria

The following factory finds active customers whose names start with the given prefix:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import org.springframework.data.domain.ExampleMatcher.GenericPropertyMatchers;

public final class CustomerExamples {

    private CustomerExamples() {
    }

    public static Example<Customer> activeWithNamePrefix(String rawPrefix) {
        if (rawPrefix == null || rawPrefix.trim().isEmpty()) {
            throw new IllegalArgumentException("Name prefix must not be blank");
        }

        Customer probe = new Customer();
        probe.setFullName(rawPrefix.trim());
        probe.setActive(Boolean.TRUE);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnorePaths("id", "email")
            .withIgnoreNullValues()
            .withMatcher(
                "fullName",
                GenericPropertyMatchers.startsWith().ignoreCase()
            );

        return Example.of(probe, matcher);
    }
}
```

`active` uses `Boolean` so the model can represent an absent state when needed; in this factory it is explicitly set to `true`. `id` and `email` do not belong to the filter, so they are explicitly ignored.

In the following snippets, assume the service already has `CustomerRepository repository` and creates:

```java
Example<Customer> example = CustomerExamples.activeWithNamePrefix(" Linh ");

Sort stableSort = Sort.by(
    Sort.Order.asc("fullName"),
    Sort.Order.asc("id")
);
```

The examples fetching the full list suit a small illustrative dataset. For real-world screens, choose pagination or limits appropriate to the usage requirements.

## 4. Choosing the Terminal Operation by Exact Semantics

The operations below differ in more than just their Java return type. They express different expectations about cardinality and how results are consumed.

| Method | Result | No matching record | Multiple matching records |
| --- | --- | --- | --- |
| `one()` | `Optional<T>` | `Optional.empty()` | Error because the result is not unique |
| `oneValue()` | Nullable `T` | `null` | Error because the result is not unique |
| `first()` | `Optional<T>` | `Optional.empty()` | Returns the first record according to applied order |
| `firstValue()` | Nullable `T` | `null` | Returns the first record according to applied order |
| `all()` | `List<T>` | Empty list | Returns matching records |
| `page(Pageable)` | `Page<T>` | Page with no content | Returns page content with pagination metadata |
| `stream()` | `Stream<T>` | Stream with no elements | Consumes elements via the store's mechanism |
| `count()` | `long` | `0` | Counts matching records |
| `exists()` | `boolean` | `false` | `true` if at least one matching record exists |

### 4.1. `one()` Checks the Uniqueness Expectation

```java
Optional<Customer> single = repository.findBy(
    example,
    query -> query.one()
);
```

If the name prefix matches multiple customers, `one()` does not arbitrarily pick one. It reports a result size error, typically represented by `IncorrectResultSizeDataAccessException` in Spring's data-access abstraction.

Use `one()` when the use case genuinely expects at most one result. Do not use it with a broad filter merely to avoid handling a list.

`one()` also does not create a uniqueness constraint in the data store and does not lock records. If business logic requires a value to be unique, an appropriate database constraint or mechanism is needed beyond choosing the read method.

### 4.2. `first()` Accepts Multiple Results

```java
Optional<Customer> first = repository.findBy(
    example,
    query -> query.sortBy(stableSort).first()
);
```

`first()` is appropriate when business logic intentionally picks the leading element, such as the customer whose name comes first in a defined order.

Adding `sortBy(...)` before `one()` does not turn `one()` into `first()`. A sorted query can still have multiple results and will still violate the uniqueness expectation.

Prefer `one()` and `first()` when the caller should represent missing data explicitly with `Optional`. Use `oneValue()` or `firstValue()` when an integration layer contract genuinely requires a nullable value and the caller handles `null` properly.

## 5. Sorting Explicitly and Preserving the Returned Configuration

Fluent configuration methods return a configured fluent query. Chain calls or retain the return value instead of assuming every call mutates the existing instance.

```java
List<Customer> customers = repository.findBy(
    example,
    query -> query.sortBy(stableSort).all()
);
```

Do not write under an assumption of mutation:

```java
// Avoid relying on sortBy mutating the query variable directly.
List<Customer> customers = repository.findBy(example, query -> {
    query.sortBy(stableSort);
    return query.all();
});
```

Field names in `Sort` are property paths on the domain model. Do not replace them with SQL column names, DTO aliases, or store-specific syntax.

### Why Is a Secondary Key Like ID Needed?

If you sort only by `fullName`, multiple customers can share the same name. The relative order among them is not uniquely determined. Adding `id` as a secondary key makes the order deterministic over the dataset under consideration, assuming IDs are unique and sortable in the store.

This is helpful for `first()` and pagination. However, deterministic ordering does not automatically create a consistent snapshot across multiple requests: data added, deleted, or modified while a user navigates pages can still cause pages to shift.

Case-insensitivity settings in `ExampleMatcher` belong to search criteria. They do not automatically configure the same rule for `Sort`. Store collation and case-sensitive sorting behavior must be checked separately.

## 6. `as(...)` and `project(...)` Solve Two Different Problems

### 6.1. `as(...)` Selects the Result Type

A projection interface may describe only the values needed for display:

```java
public interface CustomerSummary {
    String getId();
    String getFullName();
    String getEmail();
}
```

Fetching the projection via fluent query:

```java
List<CustomerSummary> summaries = repository.findBy(
    example,
    query -> query
        .as(CustomerSummary.class)
        .sortBy(stableSort)
        .all()
);
```

After `as(CustomerSummary.class)`, the element type of the fluent query switches to `CustomerSummary`, so `all()` returns `List<CustomerSummary>`.

This is not an arbitrary Java converter like `stream.map(...)`. The projection must align with metadata, property names, and the mapping mechanism supported by the implementation. Do not infer that `as(AnyClass.class)` can automatically map to any arbitrary DTO or unrelated class.

If using a class-based DTO, you must meet the constructor, naming, and data-type requirements of the store's projection mechanism. Those rules are not guaranteed by Spring Data Commons alone across all implementations.

### 6.2. `project(...)` Selects the Set of Properties

`project(...)` specifies the property paths to fetch according to the store's capabilities. Example using the collection overload:

```java
List<CustomerSummary> summaries = repository.findBy(
    example,
    query -> query
        .as(CustomerSummary.class)
        .project(Arrays.asList("id", "fullName", "email"))
        .sortBy(stableSort)
        .all()
);
```

This snippet requires `import java.util.Arrays;`. Apply this combination only when the store supports projections and corresponding property selection.

Distinguish the two options:

| Option | Question Answered |
| --- | --- |
| `as(CustomerSummary.class)` | What Java type represents the result? |
| `project(...)` | Which properties are requested in the query? |

Do not treat `project(...)` as a universal guarantee about the SQL `SELECT` clause or the number of bytes read. The store may still need identifiers, metadata, or values for mapping; some projection types also require more data than expected. Actual efficiency must be verified against the store.

If you select a subset of properties while still receiving an entity-typed object, do not treat that object as a complete entity to write back. An unfetched property does not have the same meaning as an intentional business change setting it to null.

## 7. Pagination with `page(Pageable)`

`page(...)` is suitable when the UI needs page content along with metadata such as total elements or total pages.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable pageable = PageRequest.of(0, 20, stableSort);

Page<CustomerSummary> page = repository.findBy(
    example,
    query -> query
        .as(CustomerSummary.class)
        .page(pageable)
);

List<CustomerSummary> content = page.getContent();
long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();
```

`PageRequest` page indices are zero-based (`0`), so the first page is `PageRequest.of(0, ...)`. Page size must be positive; at API boundaries, validate and cap the user-requested size according to application policy.

In the example, all sorting configuration for pagination lives inside `Pageable`. This avoids placing multiple sort requests in different places and relying on assumptions about precedence or how the implementation merges them.

### Do Not Assume Every Page Executes Exactly Two Queries

To provide the total element count, the implementation may execute an additional count operation. However, certain scenarios allow inferring the total or optimizing the count. Therefore:

- Do not promise that `page(...)` always performs only a single data access.
- Do not assert that every call executes exactly two queries either.
- Consider the cost of computing the total element count on large datasets.

`Page` does not guarantee a snapshot across multiple paginated calls. If you need stronger consistency or cursor-based traversal over a large dataset, choose a query strategy, transaction setup, and API that the store actually supports.

## 8. Using `stream()` with an Explicit Resource Lifecycle

An export routine can retrieve a `Stream`:

```java
import java.util.stream.Stream;

try (Stream<CustomerSummary> stream = repository.findBy(
        example,
        query -> query
            .as(CustomerSummary.class)
            .sortBy(stableSort)
            .stream())) {

    stream.forEach(exporter::writeRow);
}
```

`exporter` here is an application export component with a method that accepts a `CustomerSummary` to write a row.

The `stream()` call happens inside the callback in accordance with the fluent query contract. The returned value is the result `Stream`, not the query builder. Even so, consumption of the data can continue after the callback returns, so the associated resources must remain valid.

Points to maintain:

- Close the `Stream` with try-with-resources, even when processing encounters an error.
- Keep the required transaction, session, or connection active throughout consumption as required by the store.
- With JPA, pay attention to the transaction enclosing both opening and reading the `Stream` according to the application's configuration.
- Do not return a connection-backed `Stream` out of a service after the required transaction has ended.
- Do not call `parallel()` expecting the session, cursor, or connection to automatically be thread-safe.

One implementation may stream via a cursor; another may materialize the data upfront. Therefore, `stream()` does not by itself guarantee that the entire dataset is not loaded into memory.

If you immediately call `collect(...)` afterward to build a large list, the application still holds that entire list in memory. How the data is consumed matters just as much as the result type returned by the repository.

## 9. Using `count()` and `exists()` for Their Intended Purpose

If you only need the total count, retrieve the count directly:

```java
long total = repository.findBy(example, query -> query.count());
```

If you only need to check whether data exists:

```java
boolean hasMatch = repository.findBy(example, query -> query.exists());
```

Avoid loading all results just to answer those two questions:

```java
// Unnecessary when the goal is only counting or checking existence.
int total = repository.findBy(example, query -> query.all()).size();
boolean hasMatch = !repository.findBy(example, query -> query.all()).isEmpty();
```

`count()` returns `long`, suitable for counts that may exceed `int` limits. `exists()` accurately expresses needing to know only whether at least one record exists; the implementation can optimize according to store capabilities.

Do not assume `exists()` uses the exact same query or always has the same cost across all stores. Likewise, counting over complex criteria and large datasets can still be resource-intensive.

A `count` or `exists` result reflects only that single read. It does not guarantee the condition still holds in a subsequent write operation, does not grant update permission, and does not replace uniqueness constraints in the data.

## 10. Keeping Callback Responsibilities Narrow and Clear

A proper callback should consist of choosing the result shape and then executing a single deliberate fetch operation:

```java
Page<CustomerSummary> result = repository.findBy(
    example,
    query -> query.as(CustomerSummary.class).page(pageable)
);
```

Avoid turning the callback into a coordinator for unrelated work such as writing entities, calling remote APIs, or mutating the probe. Those actions make data-access counts, transaction lifetimes, and execution failures unpredictable.

Also avoid calling `count` manually and then fetching results just to assemble metadata that `Page` already provides:

```java
// Two terminal operations explicitly called in the same callback.
// Do not assume this is a single query or a shared snapshot.
return repository.findBy(example, query -> {
    long total = query.count();
    List<Customer> rows = query.sortBy(stableSort).all();
    return buildResponse(total, rows);
});
```

`buildResponse(...)` in the illustration is an application helper method. If two operations are genuinely required, you must account for and design around both the extra cost and the possibility of data changing between them. If the goal is standard pagination, prefer `page(...)`.

## 11. Abstraction Limits and Store Capabilities

`FetchableFluentQuery` standardizes how fetch options are expressed. It does not unify every query capability of JPA, MongoDB, or other stores.

Before applying an option, verify:

| Aspect | What to Verify in the Implementation |
| --- | --- |
| QBE | Does the store support the repository executor and matcher being used? |
| Property path | Are nested property paths mapped and queried as expected? |
| Projection | By what mechanism is an interface or DTO converted into results? |
| Property selection | Is `project(...)` supported, and how does it affect fetched data? |
| Sort | How are property types, collation, and null ordering handled? |
| Pagination | At what cost are page content and total elements retrieved? |
| Stream | Does it hold a cursor or connection, what transaction is needed, and where is it closed? |

Extended options such as limiting, slicing, or scrolling must be used according to the API provided by your project's library version and store. Do not infer support solely from seeing a method name in another module's documentation.

Fluent queries also do not turn QBE into an arbitrary query language. If you need complex Boolean groupings, range predicates, joins, or full-text search beyond the store's QBE capabilities, choose an appropriate query mechanism. Switching from `all()` to `page(...)` only changes how results are fetched; it does not add conditions that QBE cannot express.

## 12. Practice Scenarios

Use a store that supports the chosen operations and prepare data with multiple customers sharing a name prefix, including some with identical names but different IDs.

| Scenario | Behavior to Verify |
| --- | --- |
| No matching record | `one()` and `first()` return an empty `Optional`; `all()` returns an empty list |
| Exactly one matching record | Distinguish the result types of `one()`, `oneValue()`, and `all()` |
| Multiple matching records | `one()` reports a uniqueness expectation error; `first()` still selects the first element |
| Multiple records with the same name | Sorting with ID as a secondary key creates deterministic ordering on a fixed dataset |
| Switching to `CustomerSummary` | Accessor names and types map correctly according to the store's projection rules |
| Paginating with a small size | Content, page number, and total elements have accurate meanings |
| Error occurs midway while processing `Stream` | The `Stream` is closed and resources are not held beyond the required scope |
| Only need to know whether results exist | Use `exists()` instead of loading a list |
| Query builder returned out of callback | Recognize this as invalid usage and do not design flows around it |

Choosing a terminal method should start from the business question: whether you need a unique result, the first element, a page, a processing stream, or just a count. Only then should you configure sorting, projections, and property subsets accordingly. Organizing calls this way keeps synchronous APIs expressive of intent while respecting the responsibilities of the repository implementation and data store.
