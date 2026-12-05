# FluentQuery and Controlling Queries via Callback Functions

## 1. What Problem Does FluentQuery Solve?

A single filter can be used for many purposes: fetching a list, fetching a single record, pagination, returning a projection, counting, or checking existence. If every way of retrieving results required a separate repository method, the repository interface would quickly become long and repetitive.

In Spring Data Commons, `FluentQuery` describes the ability to customize how a query is executed and how results are retrieved through a chain of method calls. Certain repository APIs accept a **callback function**, pass a fluent query object to that function, and return whatever result the function produces.

A typical usage pattern with Query by Example (QBE):

~~~java
List<Customer> customers = repository.findBy(
        example,
        query -> query
                .sortBy(Sort.by("displayName").ascending())
                .all());
~~~

Read this expression in three steps:

1. `example` specifies which customers to find.
2. The callback configures sorting on the `query` object.
3. `all()` performs the fetch operation and the callback returns the list.

The key point is that **query criteria** and **how results are fetched** serve different roles. In the QBE example, the criteria reside in `Example`; the fluent query lets you customize how that result set is read.

After this lesson, you can:

- Explain the roles of `FluentQuery` and `FetchableFluentQuery`.
- Write callbacks for `QueryByExampleExecutor.findBy`.
- Choose between fetching one, fetching the first, fetching all, paginating, counting, and checking existence.
- Understand how projections affect the return type.
- Keep the query object within its proper callback scope and use the capabilities supported by the adapter.

## 2. Related Abstractions in Spring Data Commons

### 2.1. FluentQuery and FetchableFluentQuery

`FluentQuery<T>` resides in the package:

~~~java
org.springframework.data.repository.query
~~~

It describes configuration operations such as sorting, selecting the result type, and selecting properties. In the synchronous API, the nested type `FluentQuery.FetchableFluentQuery<T>` adds fetch operations such as `all()`, `one()`, `page(...)`, `count()`, and `exists()`.

Two groups of operations can be distinguished:

| Group | Examples | Role |
| --- | --- | --- |
| Configuration | `sortBy(...)`, `as(...)`, `project(...)` | Specifies how results are read or represented |
| Terminal operation | `all()`, `one()`, `first()`, `page(...)`, `count()`, `exists()` | Executes the read requirement and produces the return value |

“Fluent” means the return value of a configuration step lets you chain the next step. It does not mean the query is asynchronous, nor does it automatically create a transaction.

For reactive APIs, Spring Data provides corresponding abstractions. Do not take the rules for `List`, `Optional`, and synchronous transactions in this lesson and apply them as-is to reactive repositories.

### 2.2. Entry Point via QueryByExampleExecutor

The general signature of the method used in this lesson:

~~~java
<S extends T, R> R findBy(
        Example<S> example,
        Function<FluentQuery.FetchableFluentQuery<S>, R> queryFunction);
~~~

Related imports:

~~~java
import java.util.function.Function;
import org.springframework.data.domain.Example;
import org.springframework.data.repository.query.FluentQuery;
~~~

Meaning of the type parameters:

| Symbol | Meaning |
| --- | --- |
| `T` | Domain type managed by the repository |
| `S extends T` | Type of the probe and the domain subset being queried |
| `FetchableFluentQuery<S>` | Query object provided to the callback |
| `R` | Final result type returned by the callback |

`R` does not have to be an entity. It can be `List<Customer>`, `Optional<Customer>`, `Page<Customer>`, a projection, `Long`, or `Boolean`, depending on the terminal operation inside the callback.

Both `Example` and the callback function must be provided validly; do not pass `null` in their place.

### 2.3. Common Contract and Concrete Implementation

`QueryByExampleExecutor` and `FluentQuery` belong to Commons, while the actual query is executed by the Spring Data module backing the repository.

The examples in this lesson use **Spring Data JPA** to provide a concrete practice target. For other modules, you need to verify their support for QBE, projections, fluent operations, and the corresponding mapping rules.

Adding an interface to a repository declaration does not automatically create a query implementation for an adapter that does not support it. Other APIs may also expose fluent callbacks, but you must use the exact signatures they publish.

## 3. Preparing the Model and Filter

### 3.1. Illustrative Entity

Place the entity and repository below in a package scanned by the JPA application. The `jakarta.persistence` annotations are part of the JPA mapping in this example, not a requirement of every Spring Data module.

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String displayName;
    private String email;
    private String country;
    private Boolean active;

    public Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getCountry() {
        return country;
    }

    public void setCountry(String country) {
        this.country = country;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
~~~

Using wrapper types `Long` and `Boolean` allows the probe to represent unset values as `null`. If primitives were used, default values like `0` or `false` could become unintended filter conditions.

Metadata fields such as ID, creation timestamp, or creator can also narrow QBE results if they have values and are not ignored. Therefore, you should create a fresh probe dedicated to the filter rather than reusing a fully loaded entity.

### 3.2. Repository

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
~~~

In this JPA example, QBE capabilities are provided through the `JpaRepository` interface hierarchy. You do not need to manually implement a `findBy` method just to run the callbacks below.

If you declare the repository using Commons interfaces such as `CrudRepository` and `QueryByExampleExecutor`, an adapter that supports that combination is still required.

### 3.3. Creating an Example as the Input Filter

~~~java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setCountry("VN");
probe.setActive(true);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id");

Example<Customer> example = Example.of(probe, matcher);
~~~

The business condition here is:

~~~text
country = "VN" AND active = true
~~~

Other properties are `null`, so they do not participate. Do not continue mutating the probe if you need to keep the criteria stable across calls: the `Example` object holds a reference to the probe rather than capturing a standalone copy of the entity's entire state.

In the following sections, `repository` is a `CustomerRepository` injected into a service or provided in a repository test. `example` is the filter created above. The code snippets demonstrate independent call patterns.

## 4. How Do Callbacks Work?

~~~mermaid
sequenceDiagram
    participant S as Service
    participant R as Repository
    participant C as Callback
    participant D as Data Store
    S->>R: findBy(example, callback)
    R->>C: Provide FetchableFluentQuery
    C->>C: sortBy / as / other configuration
    C->>D: Terminal operation via implementation
    D-->>C: Result
    C-->>R: Return R
    R-->>S: Return R
~~~

The diagram illustrates the logical flow; the details of query generation and interaction with the data store belong to the implementation.

### 4.1. Short Lambda

~~~java
import java.util.List;
import org.springframework.data.domain.Sort;

List<Customer> customers = repository.findBy(
        example,
        query -> query
                .sortBy(Sort.by(
                        Sort.Order.asc("displayName"),
                        Sort.Order.asc("id")))
                .all());
~~~

`query` is the parameter passed by the repository into the callback. You do not instantiate it with `new`, and you do not pass the repository into the callback.

### 4.2. Block Lambda

When you need to choose configuration based on input, you can use a block lambda:

~~~java
boolean descendingById = true;

List<Customer> customers = repository.findBy(example, query -> {
    Sort sort = descendingById
            ? Sort.by("id").descending()
            : Sort.by("displayName").ascending()
                    .and(Sort.by("id").ascending());

    return query.sortBy(sort).all();
});
~~~

Because the callback is a `Function` with a return value, a block lambda must return a value in all appropriate branches. Do not turn it into a block that merely invokes the query and forgets `return`.

Local variables referenced from a lambda must be `final` or *effectively final* according to Java rules. The example above does not reassign `descendingById` after initialization.

### 4.3. Using the Return Value of Configuration Steps

You should chain configuration steps and the terminal operation directly together:

~~~java
List<Customer> customers = repository.findBy(
        example,
        query -> query
                .sortBy(Sort.by("id").ascending())
                .all());
~~~

Do not assume the configuration object is mutated in place:

~~~java
// Avoid writing under the assumption that sortBy always mutates query itself:
List<Customer> customers = repository.findBy(example, query -> {
    query.sortBy(Sort.by("id").ascending());
    return query.all();
});
~~~

Configuration methods return the query object that should be used for the next step. Ignoring the return value can prevent your intended configuration from taking effect.

This rule is especially important with `as(...)` because the element type after projection may differ from the original type.

## 5. Choosing the Terminal Operation

| Need | Operation | Typical Result Type |
| --- | --- | --- |
| Fetch all results | `all()` | `List<T>` |
| Expect at most one result | `one()` | `Optional<T>` |
| Fetch the first result | `first()` | `Optional<T>` |
| Fetch a page with metadata | `page(pageable)` | `Page<T>` |
| Get only the count | `count()` | `long` |
| Ask only whether results exist | `exists()` | `boolean` |
| Read via stream | `stream()` | `Stream<T>` |

This table describes the common synchronous operations on `FetchableFluentQuery`. Additional capabilities such as limiting or scrolling must be checked against the API and support of the module in use; do not assume every operation has the same level of support across all adapters.

### 5.1. all: All Matching Results

~~~java
List<Customer> customers = repository.findBy(
        example,
        query -> query.sortBy(Sort.by("id").ascending()).all());
~~~

`all()` returns an empty list when there are no results. There is no pagination in this call, so the number of elements can be large.

If no ordering is configured, do not rely on the order observed in a single run. For list screens, deterministic sorting and data limits usually need to be stated explicitly.

### 5.2. one: At Most One Result

~~~java
import java.util.Optional;

Customer emailProbe = new Customer();
emailProbe.setEmail("an@example.com");

Example<Customer> byEmail = Example.of(
        emailProbe,
        ExampleMatcher.matchingAll()
                .withIgnoreNullValues()
                .withIgnorePaths("id"));

Optional<Customer> customer = repository.findBy(
        byEmail,
        query -> query.one());
~~~

Behavior:

- No results: `Optional.empty()`.
- Exactly one result: an `Optional` containing that result.
- More than one result: throws `IncorrectResultSizeDataAccessException`.

`one()` expresses an expectation on cardinality; it does not create a uniqueness constraint in the data store. When using case-insensitive matching, the uniqueness expectation must also align with storage rules, normalization, and data constraints.

### 5.3. first: Fetching the First Element

~~~java
Optional<Customer> first = repository.findBy(
        example,
        query -> query
                .sortBy(Sort.by(
                        Sort.Order.asc("displayName"),
                        Sort.Order.asc("id")))
                .first());
~~~

`first()` does not assert that the result set has only one element. It is used when business logic accepts picking the first element according to an order.

Comparison:

| Result Set | `one()` | `first()` |
| --- | --- | --- |
| Empty | `Optional.empty()` | `Optional.empty()` |
| One element | Returns that element | Returns that element |
| Multiple elements | Result size error | Returns the first element |

Without specifying a sort order, “first” has no stable business meaning. Sorting by name and adding ID breaks ties when names are identical.

In addition to the `Optional`-returning variants, the API also provides `oneValue()` and `firstValue()` to return the value directly or `null` when absent. Choose one consistent way to represent absence; do not mistake these variants for a guarantee that data is always present.

### 5.4. count and exists: Choosing Based on the Question Being Asked

~~~java
long total = repository.findBy(example, query -> query.count());

boolean present = repository.findBy(
        example,
        query -> query.exists());
~~~

`count()` returns the matching count. `exists()` only answers whether at least one match exists. Java automatically boxes primitive results when needed to satisfy the generic type `R`, and unboxes them when assigning back to `long` or `boolean`.

Do not call `all().size()` just to count a large set. Do not call `one().isPresent()` to check whether data exists if the filter can match multiple elements.

The actual performance of `exists` and `count` depends on the implementation and data store. The fluent contract does not guarantee a fixed SQL statement or that every `exists` call uses the same execution plan.

If you simply need to count or check existence from an `Example`, the direct methods `repository.count(example)` and `repository.exists(example)` also express the intent clearly. You are not required to wrap every repository operation in a callback.

## 6. Controlling the Result Type with as

A customer picker page might only need the ID and display name instead of the entire entity. You can declare a projection:

~~~java
public interface CustomerSummary {
    Long getId();
    String getDisplayName();
}
~~~

In the JPA example, which supports this projection type:

~~~java
List<CustomerSummary> summaries = repository.findBy(
        example,
        query -> query
                .as(CustomerSummary.class)
                .sortBy(Sort.by(
                        Sort.Order.asc("displayName"),
                        Sort.Order.asc("id")))
                .all());
~~~

Read the data types along the chain:

~~~text
FetchableFluentQuery<Customer>
    -> as(CustomerSummary.class)
FetchableFluentQuery<CustomerSummary>
    -> all()
List<CustomerSummary>
~~~

`as(...)` instructs the implementation to represent results as the target type. It is not a Java type cast from `Customer` to `CustomerSummary`.

Sort properties must still be valid paths according to the domain model and the adapter's mapping capabilities. Do not assume that after `as` you can sort by any arbitrary method name on the projection.

### 6.1. Do Not Pick an Arbitrary R While Ignoring Mapping Capabilities

The callback's generic parameter `R` allows many result types, but that does not mean every Java class works with `as(...)`.

For DTOs or projections, you must satisfy the module's mapping rules: property names, constructors, data types, and related support limitations. An incompatible class can fail mapping at runtime even though the generic code compiles.

There is no guarantee that every projection always reads only the exact columns displayed in the UI. Actual query optimization depends on the projection form and the implementation.

### 6.2. Distinguishing as and project

| Operation | Intent |
| --- | --- |
| `as(ResultType.class)` | Choose the result representation type |
| `project(...)` | Request restricting the properties included in the projection |

`project` does not automatically change the generic type into a DTO and does not replace mapping rules. Reading a partially loaded entity also needs to be understood in the context of the adapter; it should not be treated casually as a full entity to modify and save back.

At an introductory level, using an explicit projection with `as(...)` makes the output data clear to readers. Combine property selection only after confirming the goal and adapter support.

## 7. Pagination Inside a Callback

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(
                Sort.Order.asc("displayName"),
                Sort.Order.asc("id")));

Page<CustomerSummary> page = repository.findBy(
        example,
        query -> query
                .as(CustomerSummary.class)
                .page(pageable));
~~~

The callback here returns `Page<CustomerSummary>`. There is no need to fetch the full list and slice a subset manually in Java.

Commonly accessed information:

~~~java
List<CustomerSummary> content = page.getContent();
int currentPage = page.getNumber();
int numberOfElements = page.getNumberOfElements();
long totalElements = page.getTotalElements();
boolean hasNext = page.hasNext();
~~~

Keep these distinctions in mind:

- `getNumber()` uses a zero-based page index (`0`).
- `getNumberOfElements()` is the number of elements in the current page.
- `getTotalElements()` is the total number of matching elements according to pagination metadata.
- A requested page may be empty because it is out of range, even when the filter still matches results on earlier pages.

The example places all ordering inside `PageRequest`, so there is no need to call `sortBy` before `page`. When combining multiple sort sources or limit configurations, verify the precedence rules of the API and implementation; avoid writing overlapping configurations and relying on guesswork.

To obtain the total element count for `Page`, the implementation may need an additional count query. Certain cases allow inferring the total and skipping a separate count step; do not assume every call always executes exactly two queries.

If the page already provides the matching total, do not invoke another `count` callback just to retrieve the same information again.

For pagination inputs coming from users, validate the page number, page size, and allowed sort properties before execution. `PageRequest` requires a non-negative page number and a size greater than `0`; the upper bound is defined by the application.

## 8. Extracting a Callback into a Explicitly Typed Function

An inline lambda is usually the most concise form. When you want to name a retrieval strategy or make generic types explicit, you can extract the callback:

~~~java
import java.util.List;
import java.util.function.Function;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.query.FluentQuery;

Function<
        FluentQuery.FetchableFluentQuery<Customer>,
        List<CustomerSummary>> readSummaries =
        query -> query
                .as(CustomerSummary.class)
                .sortBy(Sort.by(
                        Sort.Order.asc("displayName"),
                        Sort.Order.asc("id")))
                .all();

List<CustomerSummary> summaries =
        repository.findBy(example, readSummaries);
~~~

`readSummaries` stores **configuration and read behavior**. Each time `findBy` is called, the repository provides a new query object appropriate for that invocation.

Extracting a callback does not mean saving the query from a previous run. You can reuse a stateless function; do not reuse a query object that has escaped the callback.

There is no need to create a separate callback class for every simple call. Extract it only when it clarifies intent or serves genuine reuse.

## 9. Query Lifetime Scope: Execute Inside the Callback

The fluent query object supplied by the repository is only valid within the scope of the `findBy` call. The callback must return **the query result**, not the fluent query object itself.

### 9.1. Returning the Produced Result

~~~java
List<Customer> customers = repository.findBy(
        example,
        query -> query.sortBy(Sort.by("id")).all());
~~~

Here the callback ends with `all()` and returns `List<Customer>`, matching the API's purpose.

### 9.2. Do Not Return the Builder Outside

~~~java
// Invalid usage; do not put this into an execution flow:
FluentQuery.FetchableFluentQuery<Customer> escaped =
        repository.findBy(example, query -> query);
~~~

Generics might make this snippet look type-valid, but the `findBy` contract forbids returning the fluent query object. The API specifies `InvalidDataAccessApiUsageException` when a callback returns the query instead of a result.

Configuring the query and then returning it does not solve the problem either:

~~~java
// Still invalid:
repository.findBy(
        example,
        query -> query.sortBy(Sort.by("id")));
~~~

`sortBy` is a configuration step, not the result to return to the caller.

### 9.3. Do Not Defer Using the Query

Do not store the query in a service field, cache, or closure to execute after `findBy` has returned.

Examples of patterns to avoid:

~~~java
// Do not pass the query into work that runs after the callback:
// query -> () -> query.all()
//
// Do not push the query into an asynchronous task:
// query -> CompletableFuture.supplyAsync(query::all)
~~~

These patterns retain a reference to the query for use outside its guaranteed scope. The fact that Java allows creating a lambda or future does not extend the lifetime of the query.

If the application needs to execute the query at another time, keep the **search input** or a valid read function and make a fresh repository call at that time. The transaction mechanism and execution context for that work must be designed separately.

## 10. Stream Is a Result with Resources to Manage

`stream()` is a terminal operation provided by the API. Receiving a `Stream` through this operation is different from returning the fluent query object to configure and execute later.

With JPA, you should consume the stream within an appropriate read transaction scope and close it with `try-with-resources`:

~~~java
import java.util.stream.Stream;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerNameStatisticsService {

    private final CustomerRepository repository;

    public CustomerNameStatisticsService(
            CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public long countNamesContaining(String fragment) {
        if (fragment == null || fragment.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    "Search name fragment must be provided");
        }

        String needle = fragment.trim();

        Customer probe = new Customer();
        probe.setActive(true);

        Example<Customer> example = Example.of(
                probe,
                ExampleMatcher.matchingAll()
                        .withIgnoreNullValues()
                        .withIgnorePaths("id"));

        try (Stream<Customer> customers =
                repository.findBy(
                        example,
                        query -> query.stream())) {

            return customers
                    .map(Customer::getDisplayName)
                    .filter(name -> name != null)
                    .filter(name -> name.contains(needle))
                    .count();
        }
    }
}
~~~

This snippet reuses the `Example` and `ExampleMatcher` imports from the preparation section. For the transaction annotation to take effect in Spring's standard proxy model, the method must be invoked through the managed service bean.

The example illustrates stream lifecycle and resource management. If the name condition can be expressed directly with QBE, put it in the matcher and let the data store filter and count rather than loading the data into Java.

`Stream` does not by itself guarantee low memory usage: the adapter, driver, persistence context, and how elements are processed all matter. Do not return a stream out of a service whose transaction has already ended and assume the caller can safely keep reading from it.

## 11. A Complete Service Using Callbacks

The following example serves two read needs: a projection page for a search screen and the first element by name. The types `Customer`, `CustomerSummary`, and `CustomerRepository` were defined above.

~~~java
import java.util.Optional;
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class CustomerLookupService {

    private final CustomerRepository repository;

    public CustomerLookupService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Page<CustomerSummary> search(
            String country,
            int page,
            int size) {

        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "Page must be >= 0; size must be between 1 and 100");
        }

        Sort sort = Sort.by(
                Sort.Order.asc("displayName"),
                Sort.Order.asc("id"));

        PageRequest pageable = PageRequest.of(page, size, sort);

        return repository.findBy(
                activeInCountry(country),
                query -> query
                        .as(CustomerSummary.class)
                        .page(pageable));
    }

    public Optional<CustomerSummary> firstByName(
            String country) {

        return repository.findBy(
                activeInCountry(country),
                query -> query
                        .as(CustomerSummary.class)
                        .sortBy(Sort.by(
                                Sort.Order.asc("displayName"),
                                Sort.Order.asc("id")))
                        .first());
    }

    private static Example<Customer> activeInCountry(
            String country) {

        if (country == null || country.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    "Country code must be provided");
        }

        Customer probe = new Customer();
        probe.setCountry(country.trim());
        probe.setActive(true);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
                .withIgnoreNullValues()
                .withIgnorePaths("id");

        return Example.of(probe, matcher);
    }
}
~~~

Three points stand out in this service:

1. `activeInCountry` centralizes the criteria definition, creating a fresh probe on every call.
2. The callback only configures how data is retrieved and returns the result immediately inside `findBy`.
3. The service return types express the caller's needs: a projection page or an optional projection.

The read transaction in the example is a choice for the JPA service; the callback does not create it automatically, and `readOnly` does not inherently provide a fixed snapshot across separate reads.

You do not need to define a new derived query for every way of presenting the same filter. Conversely, you are not required to use fluent queries when a simple repository method already expresses the requirement clearly.

## 12. Observing Behavior on Concrete Data

Assume the data remains stable while executing the calls:

| id | displayName | country | active |
| --- | --- | --- | --- |
| 1 | An Nguyen | VN | true |
| 2 | Binh Tran | VN | true |
| 3 | Chi Le | VN | false |
| 4 | David | US | true |

With `example` being `country = "VN" AND active = true`:

| Callback | Expected Result |
| --- | --- |
| `q -> q.sortBy(Sort.by("id")).all()` | List of IDs `1` and `2` |
| `q -> q.count()` | `2L` |
| `q -> q.exists()` | `true` |
| `q -> q.one()` | Error because more than one result matches |
| `q -> q.sortBy(Sort.by("id")).first()` | Customer ID `1` in an `Optional` |
| `q -> q.as(CustomerSummary.class).all()` | Two projections, order not guaranteed by default |
| `q -> q.page(PageRequest.of(0, 1, Sort.by("id")))` | Page containing ID `1` and total metadata `2` |

If the country condition is changed to a value absent from the data:

- `all()` returns an empty list.
- `one()` and `first()` return `Optional.empty()`.
- `count()` equals `0` and `exists()` equals `false`.
- `page(...)` returns a page with no content.

Each callback is a separate read request. When data changes concurrently, do not use results from multiple calls to infer that all of them saw the exact same data state.

## 13. Limitations to Understand Correctly

### 13.1. FluentQuery Does Not Replace a Query Criteria Language

The chain:

~~~java
query.as(CustomerSummary.class)
        .sortBy(Sort.by("id"))
        .all()
~~~

does not add conditions for `country`, `active`, or a date range. With the QBE entry point, those conditions are expressed via `Example` and the matcher's capabilities.

If you need date ranges, greater-than/less-than comparisons, nested `AND`/`OR` groups, joins, or complex aggregations, choose the appropriate query tool for the module. For example, JPA can use Specifications or custom queries.

Fluent query controls execution over supported input criteria; it does not turn QBE into a general-purpose query language.

### 13.2. Callbacks Do Not Automatically Apply to Every Repository Method

Do not add an arbitrary `Function` parameter to a derived query and assume Spring will supply `FetchableFluentQuery`:

~~~java
// Do not assume this declaration is automatically supported:
// <R> R findByCountry(
//         String country,
//         Function<FetchableFluentQuery<Customer>, R> callback);
~~~

You must use a callback entry point published by the API or concrete implementation, such as `QueryByExampleExecutor.findBy(example, queryFunction)` covered in this lesson.

### 13.3. Do Not Attribute Guarantees That Callbacks Do Not Provide

A callback does not inherently:

- Combine multiple terminal operations into a single query.
- Create a transaction or raise the isolation level.
- Freeze data in the store between calls.
- Guarantee that a projection always maps successfully.
- Guarantee that every module supports all fluent operations.
- Automatically make an unbounded query inexpensive in resources.

You can write multiple terminal operations inside one lambda, but they may still execute as separate queries. Usually you should pick one result that fits the need; use `Page` when you need both a page and metadata instead of calling `all` followed by `count`.

## 14. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Callback does not return the needed data | Ends at `sortBy` or returns `query` itself | End with `all`, `page`, `one`, or another appropriate terminal operation |
| Sorting is not applied as intended | Ignored the return value from the configuration step | Chain method calls or reassign the configured query |
| `one` throws an error when multiple results exist | Confused “at most one” with “get the first” | Choose `first` with an explicit order if business rules allow |
| First result changes across runs | Missing deterministic ordering | Sort by business criteria plus a tie-breaker criterion |
| Projection causes a mapping error | Target type is incompatible with the module or data | Check properties, constructors, and projection support |
| Stream fails when the caller keeps reading | Resources or transaction already closed | Consume and close the stream within the appropriate scope |
| List and count do not match | Different filters or different read timestamps | Share filter logic and understand consistency levels |
| Repository does not support the desired call | Generalized one adapter's capability to all modules | Use the right interface, version, and supporting implementation |

When reading a fluent call, identify in order: **input criteria**, **read configuration**, **terminal operation**, and **return type**. When these four parts are clear, callbacks are usually concise, easy to test, and accurately express the service's intent.
