# ReactiveFluentQuery and Its Terminal Operations

`ReactiveFluentQuery` is the fluent query variant for reactive queries in Spring Data Commons. Instead of immediately returning an object, list, or count, its terminal operations return publishers such as `Mono<T>` and `Flux<T>`.

The change goes beyond the return type. Applications must understand subscription timing, how absence of data is represented, how errors propagate, and how queries compose into a complete reactive pipeline.

## 1. Objectives and Scope

After this lesson, you can:

- Use fluent queries inside the `ReactiveQueryByExampleExecutor.findBy` callback.
- Choose appropriately among `first`, `one`, `all`, `count`, `exists`, and pagination when supported.
- Distinguish `Mono.empty()`, `Mono.just(false)`, and `Mono.just(0L)`.
- Handle missing data and multiple-results cases.
- Return publishers to the caller without manually creating subscriptions or blocking execution threads.
- Recognize limits imposed by modules, drivers, and Spring Data versions.

This lesson uses Query by Example (QBE) as the criteria source. `ReactiveFluentQuery<T>` is a nested interface inside `org.springframework.data.repository.query.FluentQuery`. The repository requires a module that genuinely supports reactive QBE and the operations used.

A reactive interface in Commons does not turn a synchronous driver into a reactive driver. Projection types, sort paths, pagination, and query execution must still fit the specific storage module.

## 2. How Mono and Flux Change the Return Contract

In Reactor:

- `Mono<T>` emits at most one element and then completes; it can also complete without emitting any element.
- `Flux<T>` can emit multiple elements, zero elements, or terminate with an error.
- Errors during execution propagate via the error signal rather than becoming a regular data item.
- Publishers never emit null values. Having no element and having an element carrying `false` or `0L` are distinct states.

Examples:

```java
Mono<Customer> customer;
Mono<Long> total;
Mono<Boolean> found;
Flux<Customer> customers;
```

This snippet requires imports:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
```

The type `Mono<Customer>` does not mean a customer is already present in memory. It represents a source that can emit a customer, complete empty, or signal an error when executed.

## 3. Repository and Sample Data

### 3.1. Minimal Domain

The examples assume the `Customer` domain class has getters, setters, and mappings matching the module in use:

| Property | Java Type | Role |
| --- | --- | --- |
| `id` | `Long` | Unique identifier |
| `displayName` | `String` | Display name |
| `email` | `String` | Lookup email |
| `country` | `String` | Country code |

Reference fields are left unset on a new probe. If a real domain class has primitive fields or field initializers, control them carefully so they do not add unintended filter criteria.

The repository declares only the capability needed for this lesson:

```java
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.ReactiveQueryByExampleExecutor;

public interface CustomerRepository
        extends Repository<Customer, Long>,
                ReactiveQueryByExampleExecutor<Customer> {
}
```

`Repository` is a marker interface. The reactive module must be able to generate the corresponding implementation; the declaration above does not automatically supply all CRUD methods.

### 3.2. Creating an Example

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setCountry("VN");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnoreNullValues();

Example<Customer> example = Example.of(probe, matcher);
```

In the following snippets, `customerRepository` is the application-provided repository, and `example` is the `VN` country filter. The snippets are independent usage options and do not need to be invoked sequentially together.

It is assumed that matching on country code aligns with the matcher and storage module.

### 3.3. Data for Comparing Results

| id | displayName | email | country |
| --- | --- | --- | --- |
| 101 | An | shared@example.test | VN |
| 102 | An | shared@example.test | VN |
| 103 | Binh | binh@example.test | TH |
| 104 | Chi | chi@example.test | VN |

Country `VN` has three matches, `TH` has one match, and `JP` has no matches. The duplicate email is kept intentionally to illustrate non-unique cases.

## 4. Comparison Table of Terminal Operations

For the `ReactiveFluentQuery<T>` under consideration, without a separate limit on the query:

| Terminal Operation | Return Type | No Results | One Result | Multiple Results |
| --- | --- | --- | --- | --- |
| `first()` | `Mono<T>` | Completes empty | Emits that element | Emits first element by sort order |
| `one()` | `Mono<T>` | Completes empty | Emits that element | Signals `IncorrectResultSizeDataAccessException` |
| `all()` | `Flux<T>` | Completes empty | Emits one element | Emits matching elements |
| `count()` | `Mono<Long>` | Emits `0L` | Emits `1L` | Emits matching count |
| `exists()` | `Mono<Boolean>` | Emits `false` | Emits `true` | Emits `true` |

If your version and module support `page(Pageable)`, it returns `Mono<Page<T>>`: a single `Page` element holding content and pagination metadata. A page with no content is still a `Page` object, not an empty publisher.

Compared with synchronous fluent queries:

- `Optional<T>` in `first` and `one` becomes `Mono<T>`, which may complete empty.
- `List<T>` in `all` becomes `Flux<T>`.
- `long` and `boolean` are wrapped in `Mono<Long>` and `Mono<Boolean>`.

Do not wrap results into `Mono<Optional<T>>` or `Mono<Flux<T>>` unless a caller has a specific contract requiring those nested types.

## 5. first(): Receiving the First Element in Order

```java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("displayName"),
    Sort.Order.asc("id")
);

Mono<Customer> firstCustomer = customerRepository.findBy(
    example,
    query -> query
        .sortBy(sort)
        .first()
);
```

When subscribed to and executed successfully against the sample dataset, the publisher emits customer `101` and completes.

`An` precedes `Chi` under the example's assumed ordering. The two records named `An` are ordered by ascending `id`.

Without a `Sort`, “first” should not be assumed to mean smallest ID, newest record, or insertion order. Property names in `Sort` are domain property names like `displayName`, not column names or getter names.

`first()` permits multiple matching records. It picks one element and is not used to verify uniqueness. If business logic requires detecting duplicate data, use the contract of `one()`.

## 6. one(): At Most One Result, Error on Multiple

```java
Mono<Customer> uniqueCustomer = customerRepository.findBy(
    example,
    query -> query.one()
);
```

Because `example` for country `VN` matches three customers, execution signals `org.springframework.dao.IncorrectResultSizeDataAccessException`.

If using an `Example` searching for `TH`, the publisher emits customer `103`. If searching for `JP`, the publisher completes empty.

`one()` does not mean an element is guaranteed to be found. It requires that no more than one element matches. To require exactly one element, the application must additionally handle the empty case:

```java
Mono<Customer> requiredCustomer = customerRepository.findBy(
    example,
    query -> query.one()
).switchIfEmpty(
    Mono.error(new IllegalStateException(
        "Customer not found"
    ))
);
```

Both situations remain distinct:

- No data: the `switchIfEmpty` fallback emits an application error.
- Multiple records: the cardinality error from `one()` propagates downstream.

Adding `sortBy` before `one()` does not turn three results into one. If you only want to pick the leading element, use `first()`.

Also do not use `all().take(1).singleOrEmpty()` to check uniqueness: `take(1)` already truncates the stream to one element and hides the fact that the source may have multiple results.

## 7. all(): Multiple Elements as a Flux

```java
Flux<Customer> customers = customerRepository.findBy(
    example,
    query -> query
        .sortBy(sort)
        .all()
);
```

With the sample data, the stream emits customers `101`, `102`, and `104` in order, then completes.

The difference from the synchronous variant is that `all()` returns `Flux<Customer>`, not `List<Customer>`. The application can transform each element as it flows through the pipeline:

```java
public record CustomerSummary(
    Long id,
    String displayName
) {}
```

```java
Flux<CustomerSummary> summaries = customers.map(
    customer -> new CustomerSummary(
        customer.getId(),
        customer.getDisplayName()
    )
);
```

The record example uses Java 17+; a regular DTO class can also be used instead.

If the caller genuinely needs a list:

```java
import java.util.List;

Mono<List<Customer>> customerList = customers.collectList();
```

`collectList()` waits for the source to complete and gathers elements into memory. When the source is empty, it emits an empty list rather than completing without an element.

Therefore:

```text
Empty Flux
    -> collectList()
    -> Mono emitting an empty List
```

Do not use `collectList()` on a potentially huge dataset if business logic does not require the entire list.

### 7.1. Backpressure Does Not Replace Business Pagination

`Flux` participates in the backpressure protocol: a subscriber can request how many items it is ready to receive. However, that does not mean an HTTP request automatically gets a page number, total page count, or a query bounded to the exact requested element count.

How data is batched, buffered, and how demand propagates down to the driver depends on the implementation. Backpressure does not guarantee memory stays bounded to a small constant, nor does it replace proper query design.

If a screen needs page 0, size 20, and the total count, you need a supported pagination API; do not simply tack `take(20)` onto a `Flux` and treat it as a complete `Page`.

## 8. count(): A Mono Emitting the Count, Including Zero

```java
Mono<Long> total = customerRepository.findBy(
    example,
    query -> query.count()
);
```

For country `VN`, the publisher emits `3L`. For `JP`, it emits `0L`.

This is an important distinction:

```text
No matching records
    -> count()
    -> onNext(0L)
    -> onComplete()
```

It differs from:

```text
No matching records
    -> first()
    -> onComplete() without onNext
```

Because `count` emits a value even when the count is zero, `switchIfEmpty` is not the way to handle `0L`. Use operators on the emitted value instead:

```java
Mono<Boolean> hasCustomers = total.map(
    value -> value > 0L
);
```

If the original need is only existence, use `exists()` directly. The snippet above only illustrates handling the count value.

Also distinguish:

```java
Mono<Long> countAtQuery = customerRepository.findBy(
    example,
    query -> query.count()
);

Mono<Long> countFromStream = customerRepository.findBy(
    example,
    query -> query.all()
).count();
```

In the second case, Reactor counts the elements passing through the `Flux`; the stream must read elements from the source to complete the count. The first case requests counting at the query level, giving the implementation a chance to use the store's counting mechanism.

Do not assume every module generates SQL `COUNT` or that counting is always cheap. Cost depends on predicates, indexes, store characteristics, and execution strategy.

## 9. exists(): A Mono Emitting true or false

```java
Mono<Boolean> found = customerRepository.findBy(
    example,
    query -> query.exists()
);
```

For `VN`, the publisher emits `true`; for `JP`, it emits `false`.

`false` is a valid element, so the snippet below does not turn `false` into `true`:

```java
Mono<Boolean> result = found.switchIfEmpty(
    Mono.just(true)
);
```

A fallback only runs when the source completes without emitting an element. It is not triggered just because a Boolean element has the value `false`.

To handle both branches:

```java
Mono<String> message = found.map(
    exists -> exists
        ? "Matching customer found"
        : "No matching customer found"
);
```

If each branch needs a different asynchronous operation, use `flatMap` and return the appropriate publisher from each branch.

Approaches like `all().hasElements()` can also check whether elements exist at the stream level. However, when building a fluent query and only needing existence, `query.exists()` expresses the intent directly so the module can choose how to execute it. Do not assume every phrasing produces the exact same store query.

Checking existence does not guarantee data will not change before a subsequent write step. If email must be unique, you still need a uniqueness mechanism and conflict handling appropriate for the store; `exists()` does not lock the window between checking and writing.

## 10. page(Pageable): A Page Emitted via Mono

When the version and module support reactive pagination:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable pageable = PageRequest.of(0, 20, sort);

Mono<Page<Customer>> customerPage =
    customerRepository.findBy(
        example,
        query -> query.page(pageable)
    );
```

`page` in this example is a fluent terminal operation. The result is a publisher emitting a `Page`, not a `Flux` emitting only the page content.

With condition `VN` and size 20:

- Page content has three customers.
- Total matching elements is three according to the paginated query result.
- `Page` holds page index, size, and related metadata.

If the page has no content, check `page.isEmpty()` or `page.getContent().isEmpty()` inside a reactive operator. Do not use `switchIfEmpty` expecting it to detect a `Page` with empty content.

Example mapping content to a DTO while preserving metadata:

```java
Mono<Page<CustomerSummary>> summaryPage =
    customerPage.map(page -> page.map(
        customer -> new CustomerSummary(
            customer.getId(),
            customer.getDisplayName()
        )
    ));
```

There are two different `map` calls:

- `Mono.map` transforms the emitted `Page` object.
- `Page.map` transforms each element inside the `Page`.

This conversion happens after reading `Customer`; it does not create a projection at the data store.

Total metadata may require extra counting work. Do not assume every call always executes exactly two queries. If you only need to keep reading without a total count, check which `Slice`, limiting, or scrolling APIs your module and version actually support.

## 11. Projections Before the Terminal Operation

If the module supports interface projections:

```java
public interface CustomerView {
    Long getId();
    String getDisplayName();
}
```

```java
Flux<CustomerView> views = customerRepository.findBy(
    example,
    query -> query
        .as(CustomerView.class)
        .sortBy(sort)
        .all()
);
```

You can choose `first()` instead of `all()` to receive `Mono<CustomerView>` where supported.

`as(...)` configures the result type, while `all()` or `first()` terminates the fluent request. Do not assume changing the result type causes the query to read only the columns or fields declared on the projection; verify the implementation.

Projections do not deduplicate records and do not turn `one()` into a distinct-name count check. Interface projections, constructor DTOs, and nested projections also do not have uniform support across every module.

## 12. Subscription: A Fluent Terminal Operation Is Not Yet Subscribing

The term “terminal operation” means ending the fluent query construction and returning a publisher. It does not mean the application code has already received data on that line.

With typical reactive query publishers, reading work happens upon subscription. However, Java code constructing probes, validating arguments, or invoking callbacks may execute immediately while building the pipeline, depending on how the API is called and implemented.

Therefore, separate two moments in time:

| Moment | Work That Can Occur |
| --- | --- |
| Building the pipeline | Creating the probe, creating `Example`, fluent configuration, validating inputs |
| Subscription and execution | Reading data, emitting elements, completing or propagating errors |

A service should return the fully composed publisher to its caller. In a request flow managed by a reactive framework, the framework handles subscribing.

Do not call `subscribe()` inside a service just to fetch data and return an external variable:

- Data-handling callbacks might run after the method has already returned.
- A detached subscription separates errors and cancellation from the request flow.
- The caller loses full control over the query lifecycle.

Also do not call `block()` on a thread that must remain non-blocking just to turn `Mono<Customer>` into `Customer`. Compose with `map`, `flatMap`, `switchIfEmpty` and return the publisher.

A query publisher does not automatically cache results. Subscribing twice can execute the query twice and observe newer data; do not infer that two subscriptions share the same data or transaction.

## 13. Complete Service Example Returning a Mono

The method below sits inside a service that already holds `customerRepository`:

```java
public Mono<Customer> findRequiredByEmail(String email) {
    return Mono.defer(() -> {
        if (email == null || email.isBlank()) {
            return Mono.error(new IllegalArgumentException(
                "Search email must not be blank"
            ));
        }

        Customer probe = new Customer();
        probe.setEmail(email);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnoreNullValues()
            .withMatcher(
                "email",
                ExampleMatcher.GenericPropertyMatchers.exact()
            );

        Example<Customer> emailExample =
            Example.of(probe, matcher);

        return customerRepository.findBy(
            emailExample,
            query -> query.one()
        ).switchIfEmpty(
            Mono.error(new IllegalStateException(
                "Customer not found"
            ))
        );
    });
}
```

This snippet uses Java 11+ `String.isBlank()`, along with the Reactor and Spring Data imports introduced earlier.

Behavior:

1. Validates the input when the publisher is subscribed to.
2. Creates a dedicated probe on each execution of `Mono.defer`'s supplier.
3. Looks up with an at-most-one-result contract.
4. Turns missing data into an application error.
5. Propagates multiple-result errors or query errors to the caller.

`Mono.defer` defers query construction inside the supplier as well. It does not turn a blocking call into non-blocking I/O and does not replace transactions.

Creating a fresh probe prevents sharing a mutable sample object across subscriptions. Do not mutate a probe after building a pipeline expecting that to be a safe way to change criteria.

Email matching rules must align with business logic and the data store, including normalization, case sensitivity, and collation. Exact matching in the matcher does not automatically create a unique constraint or unique index.

## 14. Handling Errors in the Right Place

Data-reading errors during reactive execution propagate via the error signal. A `try/catch` block around creating the `Mono` will not catch errors thrown later when the publisher is subscribed to.

You can map the multiple-results error specifically:

```java
import org.springframework.dao.IncorrectResultSizeDataAccessException;
```

```java
Mono<Customer> customer = findRequiredByEmail(
    "shared@example.test"
).onErrorMap(
    IncorrectResultSizeDataAccessException.class,
    error -> new IllegalStateException(
        "Customer data does not satisfy the uniqueness requirement",
        error
    )
);
```

Do not convert all errors into an empty source:

```java
Mono<Customer> hiddenFailure = customerRepository.findBy(
    example,
    query -> query.one()
).onErrorResume(error -> Mono.empty());
```

That handling can make duplicate-data errors, connection failures, and query failures all look like customer not found.

Also distinguish errors occurring before the publisher is returned, such as argument validation or errors in eager query construction. If an application contract requires routing query construction into the reactive error stream too, place that logic inside `Mono.defer` or `Flux.defer` as appropriate. Do not assume every exception inside a method returning `Mono` automatically surfaces as an error signal.

## 15. Composing Results with map and flatMap

Use `map` when the transformation function returns a plain value:

```java
Mono<CustomerSummary> summary = findRequiredByEmail(
    "chi@example.test"
).map(customer -> new CustomerSummary(
    customer.getId(),
    customer.getDisplayName()
));
```

If the next step itself returns a `Mono`, use `flatMap` to compose it into the stream. For example, assuming a service provides:

```java
Mono<CustomerSummary> enrich(Customer customer);
```

How to compose:

```java
Mono<CustomerSummary> summary = findRequiredByEmail(
    "chi@example.test"
).flatMap(customer -> summaryService.enrich(customer));
```

Using `map` with a function returning a `Mono` produces a nested publisher layer instead of directly yielding the desired result stream.

With a `Flux` involving asynchronous steps, `flatMap` can cause emission order to differ from query order because steps finish at different times. If order must be preserved through sequential processing, consider `concatMap` while evaluating concurrency and performance against requirements.

A related detail is identical method names at different API layers:

| Call | Meaning |
| --- | --- |
| `query.all()` | Terminates fluent query to obtain a `Flux` of results |
| `flux.all(predicate)` | Checks whether every element of the `Flux` satisfies the predicate |
| `query.count()` | Requests a count through the query API |
| `flux.count()` | Counts elements passing through a `Flux` |

Identify whether a variable is a fluent query or a publisher before interpreting what an operator means.

## 16. Scenarios to Verify Yourself

| Scenario | Behavior to Understand |
| --- | --- |
| Search `JP` with `first` | `Mono` completes empty |
| Search `JP` with `one` | `Mono` completes empty, no error for missing data |
| Search `JP` with `count` | `Mono` emits `0L` |
| Search `JP` with `exists` | `Mono` emits `false` |
| Search `JP` with `all` then `collectList` | `Mono` emits an empty list |
| Search `VN` with `one` | Signals multiple-results error |
| Search `VN` with `first` ordered by name then ID | Emits customer `101` |
| Subscribe twice to the query source | May execute twice; does not cache by default |
| `exists` returns `false`, then another request writes data | Prior check does not prevent write conflicts |

The tables in this lesson describe contracts and logical outcomes on the sample data. When implementing, verify the exact module, mapping, and version in your project.

## 17. Self-Check Exercises

1. Why is `Optional.empty()` not used as the direct return value of reactive `one()`?
2. If `exists()` emits `false`, is `switchIfEmpty` triggered?
3. If `count()` emits `0L`, is that an empty `Mono`?
4. Why can `all().collectList()` create memory pressure?
5. Does `first()` without a `Sort` guarantee returning the newest customer?
6. Why is calling `subscribe()` inside a service not an appropriate way to turn a query result into a synchronous return variable?
7. When a module does not support the desired projection, does transforming each `Customer` to a DTO with `map` mean the store only reads the DTO fields?

Suggested answers:

1. Reactive `one` returns `Mono<T>`; absence of data is represented by completing without emitting an element.
2. No. `false` is an emitted element.
3. No. `0L` is a numeric count value.
4. Because elements are accumulated in memory until the source completes.
5. No. An order using the appropriate business property is required.
6. Because a subscription has its own asynchronous lifecycle, detaching results and errors from the returned stream.
7. No. `map` transforms data already read; it does not restrict what data is queried at the store.

The guiding principle is to choose the terminal operation according to the data requirement, preserve the meaning of emptiness and errors, and compose publishers all the way up to the layer responsible for subscription. True reactive capability must be supported end-to-end by both the module and storage driver.
