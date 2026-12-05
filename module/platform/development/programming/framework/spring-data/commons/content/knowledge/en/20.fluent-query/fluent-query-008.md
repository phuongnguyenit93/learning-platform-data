# Execution Timing in Callbacks and Limits on Reusing Query Objects

Fluent queries in Spring Data let you configure and execute a query inside a callback. This concise style can easily create the impression that the query object is a builder you can stash away, pass to another thread, or invoke again at any time. With `QueryByExampleExecutor.findBy`, the fluent query object supplied to the callback is scoped exclusively to that callback invocation.

The critical point is to distinguish the **query configuration object**, the **fetch operation**, and the **resources the result may still hold**. An already-fetched `List`, a cursor-backed `Stream`, and a reactive publisher all have different lifecycles. You cannot infer when data is read solely from the fact that the callback has returned.

This lesson focuses on the Spring Data Commons abstraction, using synchronous QBE as the primary example. Details regarding transactions, cursors, projections, and exact command dispatch timing must be checked against the store module in use.

## 1. The Usage Contract of findBy

A typical usage:

```java
List<Customer> customers = repository.findBy(
        example,
        q -> q.sortBy(Sort.by("fullName").and(Sort.by("id")))
                .all());
```

In this example:

- `example` describes the search criteria.
- `q` is the fluent query provided by the repository for the current call.
- `sortBy(...)` returns a query configuration with the corresponding sort order.
- `all()` is the list-fetching operation.
- The callback returns the result list, not the `q` object for continued execution outside.

For this synchronous branch, the query function parameter works with `FluentQuery.FetchableFluentQuery<S>`. You can think of the function's role as:

```text
FetchableFluentQuery<S> -> result R
```

The contract is not:

```text
FetchableFluentQuery<S> -> standalone builder usable anywhere
```

The query object is valid for use only during that query function call. New objects returned by configuring `q` also belong to that execution; do not treat them as a way to escape the scope boundary.

Java's type system may permit certain ways of returning or retaining a query reference. Compilability does not replace the API's lifecycle contract.

## 2. Minimal Model for Examples

Assume `Customer` has these properties:

| Java Property | Type | Role |
| --- | --- | --- |
| `id` | `Long` | Identifier |
| `fullName` | `String` | Full name |
| `email` | `String` | Email |
| `city` | `String` | City |
| `active` | `Boolean` | Active status |
| `createdAt` | `Instant` | Creation timestamp metadata |
| `version` | `Long` | Version metadata |

The examples assume a no-arg constructor and corresponding getters/setters. `Customer` mapping must fit the store; this is not a shared storage mapping usable as-is across every module.

The repository exposes QBE capability when supported by the store:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                QueryByExampleExecutor<Customer> {
}
```

Creating a new `Example` for the current request:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setCity("Huế");
probe.setActive(true);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withStringMatcher(ExampleMatcher.StringMatcher.EXACT)
        .withIgnorePaths("id", "createdAt", "version");

Example<Customer> example = Example.of(probe, matcher);
```

The following code snippets use `repository`, `example`, `java.util.List`, and `org.springframework.data.domain.Sort`. Examples using records and `Stream.toList()` assume Java 17 or newer.

A pure data result type to separate what was read from the entity:

```java
public record CustomerRow(Long id, String fullName, String email) {
    public static CustomerRow from(Customer customer) {
        return new CustomerRow(
                customer.getId(),
                customer.getFullName(),
                customer.getEmail());
    }
}
```

In the illustrative model, those three getters are scalar properties already loaded for the corresponding operation. If a real model has lazy or computed properties requiring data-store access, ensure mapping happens while required resources remain valid.

## 3. Configuring Does Not Mean Reading Results

Inside the callback, methods like `sortBy`, `as`, or `project` choose how to retrieve results. They do not by themselves request returning the list of records to the application.

```java
List<Customer> customers = repository.findBy(example, q -> {
    var ordered = q.sortBy(Sort.by("fullName").and(Sort.by("id")));
    return ordered.all();
});
```

You can break the progression into milestones:

| Milestone | Action | What to Understand |
| --- | --- | --- |
| T0 | Create probe, matcher, and `Example` | No repository fetch operation has been called yet |
| T1 | Call `findBy(example, callback)` | Repository prepares query context and invokes callback |
| T2 | Callback invokes configuration methods | Use the returned configuration object for the next step |
| T3 | Callback invokes `all()`, `count()`, or another terminal operation | Selects and executes or sets up the fetch operation per API kind |
| T4 | Callback returns the result | Do not continue using the fluent query outside |
| T5 | Caller uses the result | Result may already be materialized or still require resources, depending on type |

Do not use this table to assert that every implementation only creates internal objects at T2 or sends exactly one command at T3. Path validation, query construction, optimization, and actual data access are determined by the store. What matters is maintaining the boundary between query configuration and result retrieval.

### You Must Use the Returned Configuration

```java
List<Customer> customers = repository.findBy(example, q -> {
    q.sortBy(Sort.by("fullName"));
    return q.all();
});
```

The snippet above discards the return value of `sortBy`. Do not rely on an assumption that the method mutated `q` directly. The right way is to keep using the configured query:

```java
List<Customer> customers = repository.findBy(
        example,
        q -> q.sortBy(Sort.by("fullName").and(Sort.by("id")))
                .all());
```

## 4. Why Must You Not Return the Fluent Query Out of the Callback?

The following example violates the usage scope:

```java
// Invalid API contract example; do not use in applications.
var escapedQuery = repository.findBy(example, q -> q);
var customers = escapedQuery.all();
```

The callback has not returned the result of a query operation. It lets the query object escape the context supplied by the repository.

An implementation may detect returning the fluent query directly and reject the call. Do not rely on a specific exception type or message across all stores. More importantly, do not rely on a variant going undetected to assume that usage is valid.

Indirect ways of retaining the query suffer from the same issue:

- Assigning `q` to a service field.
- Putting the query into a collection or cache.
- Placing the query inside a response object to execute in a controller.
- Returning a function or method reference that still captures `q`.
- Passing the query to a task that runs after the callback finishes.

Adding a wrapper layer does not extend the lifetime permitted by the API. If you need to execute a new query at another time, make a fresh repository call with appropriate inputs and context.

## 5. Suppliers and Asynchronous Processing Can Let the Query Escape Scope

An easily overlooked example is returning a `Supplier`:

```java
import java.util.function.Supplier;

// Invalid example: usage of q is deferred outside the callback.
Supplier<List<Customer>> later = repository.findBy(
        example,
        q -> () -> q.all());

List<Customer> customers = later.get();
```

The callback literally returns a function. That function only uses `q` when `get()` is called, after the original callback has already ended.

Similarly, do not hand the query off to a worker thread:

```java
import java.util.concurrent.CompletableFuture;

// Invalid example: query is passed off to another task.
CompletableFuture<List<Customer>> later = repository.findBy(
        example,
        q -> CompletableFuture.supplyAsync(q::all));
```

When the other thread runs is nondeterministic. Beyond the query scope boundary, thread-bound transaction context from the synchronous path also does not transfer automatically just because there is a method reference.

If asynchronous processing is needed, the new task should receive input values such as city, limit, or request identifier. That task calls an appropriate service method, creates a probe and `Example` for its own execution, and invokes the repository in its own context.

You can use a `Supplier` as a description of new work if each invocation performs a fresh repository call. The distinction is that the function calls `repository.findBy(...)` to receive a new query, rather than retaining a query from a finished callback. Transactions, inputs, and concurrency still need to be designed for real requirements.

## 6. How Far Can a Query Be Reused Within the Same Callback?

Within one callback, you can derive configurations and invoke multiple operations when supported by the API and store. Scope limits do not mean a callback can only contain a single line.

Example fetching both total count and list:

```java
public record CustomerBatch(long total, List<CustomerRow> rows) {
}
```

```java
CustomerBatch batch = repository.findBy(example, q -> {
    long total = q.count();

    List<CustomerRow> rows = q
            .sortBy(Sort.by("fullName").and(Sort.by("id")))
            .all()
            .stream()
            .map(CustomerRow::from)
            .toList();

    return new CustomerBatch(total, rows);
});
```

Both operations are requested while the callback is still running. The callback returns result data, not the query.

However, `count()` and `all()` are two operations. Do not treat the fluent query as a result cache and claim the second call reuses data fetched by the first. Also do not assume both operations share a consistent snapshot merely because they sit in the same lambda.

Data can change between operations depending on transactions, isolation levels, and the store. When you need a page with metadata, consider the `page(...)` operation supported by the API; if stronger consistency requirements exist, design them at the transaction and data-store layers.

Similarly, calling `all()` twice inside the same callback issues two list-fetching requests, not a reread of an existing `List` variable. If you want to reuse the same fetched data, store the resulting list in a local variable and process that variable.

## 7. Callback Boundaries Differ from Transaction Boundaries

Two scopes must be distinguished:

| Scope | What Is Managed |
| --- | --- |
| Callback invocation | When the repository-supplied fluent query may be used |
| Transaction, session, or cursor | How long resources needed for reading data remain valid |

A callback can run inside a transaction already opened by a service. When the callback returns, the service's transaction may continue until the service method finishes.

Conversely, merely because a callback produced a result object does not mean all resources the result needs will stay alive after the repository method or transaction ends.

With `List<Customer>` from `all()`, the list of elements from the fetch operation has already been received when the synchronous branch returns. That does not mean every lazy relationship graph on each entity was loaded. Accessing lazy relationships or properties after the persistence context closes depends on the store's mechanism and may fail—or trigger extra queries while an appropriate context still exists.

One way to control output is mapping the needed properties to a pure data DTO inside the service while resources remain valid. Choosing a DTO does not automatically eliminate all extra queries; data loading must still be designed for the actual requirement.

`@Transactional(readOnly = true)` also does not mean an automatic fixed snapshot or that every call uses a single statement. Exact semantics must be understood according to the transaction manager, store, and isolation level.

## 8. Stream Is a Result, Yet May Still Hold Resources

A `Stream<T>` returned from the fluent `stream()` operation is a result designed by the API for sequential processing. It differs from the fluent query object. Even so, a stream may be bound to a cursor, connection, or session and must be closed.

Do not assume all data has already been read just because `q.stream()` was called inside the callback. Depending on the implementation, opening the query and reading each element may occur at different times. Consuming the stream must take place within an appropriate resource scope.

### Example Reading a Stream in a Transactional Service

The following example targets a synchronous store context supporting streaming and corresponding transactions, such as an appropriately configured JPA setup:

```java
import java.util.function.Consumer;
import java.util.stream.Stream;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerExportService {

    private final CustomerRepository repository;

    public CustomerExportService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public void exportActiveCustomers(Consumer<CustomerRow> sink) {
        Customer probe = new Customer();
        probe.setActive(true);

        Example<Customer> example = Example.of(
                probe,
                ExampleMatcher.matchingAll()
                        .withIgnoreNullValues()
                        .withIgnorePaths("id", "createdAt", "version"));

        try (Stream<Customer> customers = repository.findBy(
                example,
                q -> q.sortBy(Sort.by("id"))
                        .stream())) {

            customers.forEach(customer ->
                    sink.accept(CustomerRow.from(customer)));
        }
    }
}
```

The service method must be invoked through the mechanism that makes the transaction actually active, such as via a Spring proxy in standard transaction configuration. Do not treat the annotation as sufficient proof if the actual call site bypasses that mechanism.

In this example:

1. The query is configured and the `stream()` operation is selected inside the callback.
2. The repository returns the result stream, not the fluent query.
3. The stream is consumed while the transactional service method is still running.
4. `try-with-resources` closes the stream both on normal completion and on exceptions.
5. Data passed to `sink` is `CustomerRow`, containing only the needed scalar values.

Do not pass the stream to another thread or store it in a field for later use. Also do not call `parallel()` expecting data-access resources to become thread-safe automatically.

### Returning a Stream from a Service Can Lose the Required Scope

A transactional method that immediately returns a stream may terminate its transaction before the caller begins iterating the stream. In that case, having called `stream()` inside the callback does not guarantee the cursor or session remains valid.

If your architecture must expose a stream across a boundary, specify clearly who holds the resource, who closes it, and how the transaction encloses consumption. For APIs only needing moderately sized data, returning a materialized result or a page usually has an easier lifecycle to manage.

## 9. Reuse Query Functions, Do Not Retain Query Objects

What can be reused is configuration and mapping logic. Each repository call supplies a query object for that call's callback.

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.repository.query.FluentQuery.FetchableFluentQuery;

final class CustomerQueries {

    private CustomerQueries() {
    }

    static List<CustomerRow> orderedRows(
            FetchableFluentQuery<Customer> query) {

        return query
                .sortBy(Sort.by("fullName").and(Sort.by("id")))
                .all()
                .stream()
                .map(CustomerRow::from)
                .toList();
    }
}
```

Applying it in a call:

```java
List<CustomerRow> rows = repository.findBy(
        example,
        CustomerQueries::orderedRows);
```

The method reference reuses the processing recipe. It does not hold an old query; the `query` parameter is provided for each execution.

You can also use a `Function` with no shared mutable state. Avoid letting a callback capture a probe from a previous request, mutable tenant state, or data that multiple threads could modify concurrently.

### Controlling Inputs per Invocation

A matcher can serve as a baseline configuration because `ExampleMatcher` configuration methods return new matchers. However, the probe object itself may still be mutable.

Do not treat `Example.of(probe, matcher)` as a deep copy of the entire probe and its referenced graph. If one thread mutates the probe while another query uses it, search criteria may no longer match expectations.

An easy-to-control approach is creating a fresh probe and `Example` per request while reusing immutable configurations or stateless functions. An `Example` should only be shared when the application genuinely guarantees its referenced data is never mutated in conflicting ways.

## 10. Which Objects Can Be Reused?

| Object | Appropriate Usage |
| --- | --- |
| `ExampleMatcher` configuration | Can be used as a baseline configuration, retaining new values when configured further |
| `Sort` value | Can be used as an ordering descriptor when managed as immutable configuration |
| Projection types, DTOs, and mapping functions | Reusable according to store and application capabilities |
| Stateless callback | Can be invoked repeatedly with a fresh query supplied by each repository call |
| Probe with setters or mutable graph | Create per request; control all mutations if shared |
| `Example` referencing a probe | Not by default a deep, immutable snapshot of sample data |
| Fluent query provided in callback | Use only during that callback invocation |
| `Stream` from a query operation | Consume within a valid resource scope, use once, and close properly |
| Materialized list of DTOs | Can be passed to downstream steps per application data and caching contracts |
| Entity or projection still depending on lazy loading | Check persistence context state and already-loaded data |

This table separates configuration reusability from result reusability. Caching a materialized list of DTOs is an application decision regarding freshness and access rights. Caching a fluent query holding an old execution context violates the query's usage scope.

Re-invoking a stateless callback also does not mean subsequent runs yield identical data. Every query remains subject to current data, transactions, isolation levels, and whatever caching the store actually uses.

## 11. The Reactive Branch Has Different Execution Timing

The main examples in this lesson use synchronous `QueryByExampleExecutor`. With the corresponding reactive API, a terminal operation creates a publisher instead of blocking to retrieve a list immediately.

Keep this distinction clear:

```text
Inside callback:
    configure fluent query
    call fetch operation to create a publisher per the reactive API
    return the resulting publisher

Upon subscription:
    perform data reading via the publisher and store
```

Therefore, the statement “all data must finish being read before the callback returns” does not apply universally to reactive and streaming models.

However, the fact that a publisher is designed for lazy execution does not permit stashing the fluent query object to invoke anywhere. The callback must return the result publisher produced by the API's operation. Do not use a custom deferred wrapper to hold `q` and access it after the callback scope has ended.

Reactive transactions use a context suited to reactive chains; do not equate them with holding a synchronous transaction in a `ThreadLocal`. Subscription, cancellation, and resource release must be managed according to the reactive API and store in use.

A publisher is also not automatically a cache. Re-subscribing can trigger re-execution depending on the publisher kind and application setup. This is a different issue from retaining the fluent query.

## 12. Exceptions Can Surface at Different Boundaries

A configuration error may be detected while building the query, when calling the terminal operation, or when the store actually accesses data. With lazy results, data-reading errors can also surface during consumption.

| Operation Kind | Where Errors Should Be Anticipated |
| --- | --- |
| Synchronous `all()`, `first()`, `one()` | During the operation call and as the repository returns results |
| `page(...)` | While fetching data or metadata depending on implementation |
| `stream()` | When opening the stream or while iterating elements |
| Reactive publisher | During assembly if input errors are checked eagerly, or emitted as signals on execution |

Consequently, a `try-catch` wrapping only obtaining the stream—but sitting outside stream iteration—may miss errors thrown during consumption. `try-with-resources` must wrap the consumption loop so resources close even when errors occur.

Do not interpret an out-of-scope query error as “no data” and return an empty list. Having zero results and failing to execute a query are two distinct states that the service must handle per the application contract.

## 13. Common Mistakes and Corrections

| Symptom | Possible Cause | Correction |
| --- | --- | --- |
| Returning `q` directly from `findBy` is rejected | Callback returned the query instead of a result | Choose a terminal operation inside the callback |
| Using a `Supplier` returned from callback fails on `get` | `Supplier` captured a query that left scope | Each new execution must make a fresh repository call |
| Passing `q` into `CompletableFuture` | Query and context moved to another thread | Pass inputs and issue a new query in the appropriate task |
| Calling `sortBy` leaves order unchanged | Discarded the returned configuration object | Chain calls or retain the updated query variable |
| `Stream` only fails when iteration starts | Resources already closed or error detected while reading | Consume and close the stream within a valid scope |
| `all` succeeds, yet reading relationships outside service fails | Elements are entities with lazy data | Load required data and map outputs within the proper scope |
| `count` and list mismatch in point-in-time state | Separate operations with no automatic snapshot | Design consistency via transactions and the store |
| Queries across requests interfere with each other | Shared mutable probe or stateful callback | Isolate per-request data and reuse stateless functions |
| Re-invoking query assuming it cached data | Confused query configuration with materialized results | Cache read results if you want to reuse the same data |

## 14. How to Audit a Callback-Based Design

When writing or reading fluent query code, trace the lifecycle of each object:

1. Where are the probe and `Example` created? Could anything mutate them while the query uses them?
2. Does the fluent query object appear only inside the callback and synchronous helpers called within it?
3. Does the callback return a result list, DTO, page, stream, or publisher—or a wrapper still holding the query?
4. If the result still holds resources, what scope encloses both consumption and resource closing?
5. Is the reused part a stateless recipe or an object tied to a prior execution?
6. If multiple operations exist, have freshness and consistency requirements been decided at the right layer?

Keeping the query object within callback scope gives repository calls a clear execution boundary. Reusing configurations, query functions, and result types reduces duplication while still establishing a fresh context per invocation. For streaming or reactive results, continue managing resource lifecycles according to that result type rather than treating the callback's return as a sign that all data access has finished.
