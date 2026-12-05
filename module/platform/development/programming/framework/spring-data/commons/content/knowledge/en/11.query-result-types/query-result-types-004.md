# Stream and Streamable

In the **Query Result Types** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), `Stream<T>` and `Streamable<T>` provide two distinct contracts for handling multiple results. Choosing the right contract affects how data is traversed, resource lifecycle, and how much data the application can hold in memory.

`Stream` belongs to Java; `Streamable` is a Spring Data Commons abstraction. Whether a repository supports streaming from the data store also depends on the module, provider, and driver. The main examples in this lesson use imperative repositories; transaction details are explicitly noted when discussing Spring Data JPA specifically.

## 1. Distinguishing the Two Contracts

| Aspect | `Stream<T>` | `Streamable<T>` |
| --- | --- | --- |
| Package | `java.util.stream`. | `org.springframework.data.util`. |
| Role | Processing pipeline over a data source. | Abstraction extending the traversal capabilities of `Iterable`. |
| Common usage | Build a pipeline and execute a terminal operation. | Traverse, map, filter, concatenate sources, or obtain a Stream. |
| Re-reading | Cannot reuse the same Stream after it has been consumed. | Can create traversals from the source; behavior depends on the source's characteristics. |
| Repository resources | May hold a cursor, connection, or corresponding store resource. | The interface itself does not provide a cursor-closing contract like Stream. |
| Low memory guarantee | No guarantee from the type name alone. | No guarantee from the type name alone. |

Do not infer from the word "stream" that both types read records one by one directly from the database. You must distinguish the ability to build a Java pipeline from the module's actual data retrieval mechanism.

## 2. Illustrative Repository

Suppose `Ticket` is already mapped according to the module and has:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique identifier. |
| `status` | `TicketStatus` | For example `OPEN`, `CLOSED`. |
| `priority` | `TicketPriority` | For example `LOW`, `HIGH`. |
| `queueCode` | `String` | Queue code. |

Corresponding getters such as `getId()`, `getStatus()`, and `getQueueCode()` are used in the examples.

```java
import java.util.stream.Stream;

import org.springframework.data.repository.CrudRepository;
import org.springframework.data.util.Streamable;

public interface TicketRepository extends CrudRepository<Ticket, Long> {

    Stream<Ticket> streamByStatusOrderByIdAsc(TicketStatus status);

    Streamable<Ticket> findByStatusOrderByIdAsc(TicketStatus status);

    Streamable<Ticket> findByPriorityOrderByIdAsc(
        TicketPriority priority
    );
}
```

Repository configuration, domain mapping, and connections are set up according to the module in use. Not every Spring Data module supports `Stream<T>` as a query method return type.

For modules that support it, the Stream form can use the store's native streaming mechanism instead of simply fetching a list and wrapping it with `list.stream()`. The general contract is described in [Spring Data Commons — Streaming Query Results](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.query-streaming).

## 3. Using Stream Within an Explicit Resource-Closing Scope

A Java Stream has intermediate operations like `map` and `filter` and terminal operations like `forEach`, `count`, `collect`, and `findFirst`.

Basic example:

```java
try (Stream<Ticket> tickets =
        repository.streamByStatusOrderByIdAsc(TicketStatus.OPEN)) {

    tickets
        .map(Ticket::getId)
        .forEach(System.out::println);
}
```

With streaming results from a repository, use `try-with-resources` to close the Stream whether processing succeeds, stops early, or throws an exception.

Executing a terminal operation does not replace the responsibility to close resources. `Stream` implements `AutoCloseable`; sources backed by I/O resources must be closed within the proper scope. See [Java Stream API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html).

### Consume Only Once

The following snippet reuses the same Stream:

```java
try (Stream<Ticket> tickets =
        repository.streamByStatusOrderByIdAsc(TicketStatus.OPEN)) {

    long count = tickets.count();

    // Wrong: Stream has already been consumed.
    tickets.forEach(System.out::println);
}
```

If you need both processing and counting, do both in one appropriate pass. If you intentionally open the query a second time, that is a new read, which may observe different data and incur additional cost.

### Early Termination Still Requires Closing

```java
import java.util.Optional;
import java.util.stream.Stream;

try (Stream<Ticket> tickets =
        repository.streamByStatusOrderByIdAsc(TicketStatus.OPEN)) {

    Optional<Long> firstId = tickets
        .map(Ticket::getId)
        .findFirst();

    firstId.ifPresent(System.out::println);
}
```

The example retrieves the first identifier according to the declared ID ordering. Only needing one element does not remove the requirement to close the Stream.

If the business requirement is always to take only one result, consider a bounded query supported by the module to express that intent directly in the repository contract.

## 4. Transaction Lifecycle: A JPA-Specific Example

With Spring Data JPA, consuming a query Stream typically needs to happen while the persistence context and read resources are still open. One clear way to organize this is to open, traverse, and close the Stream within the same service transaction.

```java
import java.util.Iterator;
import java.util.Objects;
import java.util.function.Consumer;
import java.util.stream.Stream;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TicketExportService {

    private final TicketRepository repository;

    public TicketExportService(TicketRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public long exportOpenIds(Consumer<Long> sink) {
        Objects.requireNonNull(sink, "sink");

        try (Stream<Ticket> tickets =
                repository.streamByStatusOrderByIdAsc(
                    TicketStatus.OPEN
                )) {

            Iterator<Ticket> iterator = tickets.iterator();
            long exported = 0;

            while (iterator.hasNext()) {
                Ticket ticket = iterator.next();
                sink.accept(ticket.getId());
                exported++;
            }

            return exported;
        }
    }
}
```

Assumptions in this example:

- `TicketRepository` is implemented by the JPA module.
- Transaction management is enabled.
- The service is invoked through a Spring bean/proxy so that the transaction annotation takes effect.
- `sink.accept(...)` is invoked while the traversal loop is running.

The resource flow is:

```text
Start service transaction
  -> invoke streaming query
  -> read each element and pass ID to sink
  -> close Stream
End transaction
```

Configuring the transaction at the service boundary covers the entire result-consumption phase. Custom-declared query methods do not automatically share the same transaction configuration as every base CRUD method. See [Spring Data JPA — Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html).

### Returning a Stream Outside a Transaction Requires a Different Contract

An example with lifecycle risk:

```java
@Transactional(readOnly = true)
public Stream<Ticket> openTickets() {
    return repository.streamByStatusOrderByIdAsc(
        TicketStatus.OPEN
    );
}
```

If this method is the outermost transaction boundary, the transaction ends when the method returns, whereas the caller may only begin consuming the Stream afterward.

Merely placing the annotation on the method creating the Stream does not guarantee that resources stay alive throughout the entire traversal. Returning a Stream to a caller requires specifying clearly who owns the resource scope and who closes it.

Also do not return a Stream from inside a `try-with-resources` block and use it outside: once execution exits the block, the resources have already been closed.

Do not assume every store requires the same transaction model as JPA. With other modules, apply the resource contract supported by that module.

## 5. Streaming Does Not Automatically Cap Memory at a Low Level

The expected benefits of sequential reading can be lost in several places.

### Collecting the Entire Result

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

try (Stream<Ticket> tickets =
        repository.streamByStatusOrderByIdAsc(TicketStatus.OPEN)) {

    List<Ticket> all = tickets.collect(Collectors.toList());
}
```

Even if the source streams, `all` still retains every collected element. For large result sets, changing `List<T>` to `Stream<T>` and then collecting back into a List does not achieve the goal of bounding memory on the application side.

### Stateful Operations

Some pipeline operations need to buffer large amounts of data:

- `sorted(...)` may have to read the entire source before emitting elements in order.
- `distinct()` must remember previously seen values.
- `collect(...)` depends on the chosen accumulation structure.

If ordering is part of the query, expressing it in the repository's query or sort mechanism gives the data store the opportunity to handle it using its capabilities.

### Buffers and Retained Entities

The return type does not solely determine how the provider or driver fetches data. You must verify the read mechanism and fetch configuration in the actual environment.

In JPA, you must also consider how many entities the persistence context retains during traversal. `readOnly = true` is not an API that guarantees constant memory usage.

When processing very large numbers of results, consider projections/DTOs, chunked reads, or batching mechanisms supported by the module. Every choice must preserve filtering criteria, ordering, and data consistency requirements.

### Java Limit vs. Query Limit

```java
tickets.limit(100);
```

is an operation on the Java pipeline. It does not prove that the query sent to the store had a limit of 100, or that the driver did not prefetch more data.

Similarly, a driver's fetch size does not equate to a page size or maximum total result count. To limit the result set in the query contract, use a limiting capability supported by the module.

## 6. Streamable Provides Convenient Operations over Iterable

`Streamable<T>` extends `Iterable<T>` and `Supplier<Stream<T>>`. It has operations such as `stream()`, `map`, `filter`, `and`, `toList`, and `toSet`. `stream()` creates a non-parallel Stream from the Iterable source. See [Streamable API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/util/Streamable.html).

Example:

```java
import java.util.List;

import org.springframework.data.util.Streamable;

Streamable<Ticket> open =
    repository.findByStatusOrderByIdAsc(TicketStatus.OPEN);

Streamable<Long> supportIds = open
    .filter(ticket -> "SUPPORT".equals(ticket.getQueueCode()))
    .map(Ticket::getId);

List<Long> ids = supportIds.toList();
```

In this snippet, the query method filters by status. Filtering by `queueCode` and mapping IDs are written after receiving the result, so they are Java-side processing; they are not pushed back into the predicates or projection of the executed query.

If business logic needs queue filtering right at the store, declare a query with both status and queue conditions. If only certain fields are needed, use a projection supported by the module rather than assuming `map` reduces the queried fields.

### Laziness in the Pipeline Does Not Mean Laziness in the Database

Transformations may be applied when traversing the source. That does not prove the repository results were not already loaded beforehand.

With a typical repository return type of `Streamable`, treat it as a convenience for multi-element result sets, not as a commitment to an open database cursor.

### Multi-Pass Reading Depends on the Source

Example with a fixed in-memory source:

```java
Streamable<Long> numbers = Streamable.of(1L, 2L, 3L);

long firstCount = numbers.stream().count();
long secondCount = numbers.stream().count();
```

The two calls create two pipelines, each counting three elements.

However, `Streamable` does not automatically create a snapshot or cache for every source. If it wraps a mutable Iterable, results across passes can differ. If using a custom supplier, the supplier must provide a source with an appropriate lifecycle for each pass.

Do not wrap an already-open query Stream in a supplier that always returns that same Stream and expect safe repeated reads.

## 7. Streamable's `and` Concatenates Sources, Not Query Predicates

Standalone example using only in-memory data:

```java
Streamable<Long> first = Streamable.of(101L, 103L);
Streamable<Long> second = Streamable.of(102L, 103L);

List<Long> ids = first.and(second).toList();
```

Result in source order:

```text
101, 103, 102, 103
```

`and` concatenates the elements. It does not deduplicate, does not perform a combined sort, and does not mean a logical AND between two query conditions.

With a repository:

```java
Streamable<Ticket> open =
    repository.findByStatusOrderByIdAsc(TicketStatus.OPEN);

Streamable<Ticket> high =
    repository.findByPriorityOrderByIdAsc(TicketPriority.HIGH);

Streamable<Ticket> combined = open.and(high);
```

Two query methods were called separately. `and` does not merge them into a single query or a UNION operation at the store.

A ticket that is both OPEN and HIGH can appear in both sources and thus appear twice when concatenated. Ascending order within each source also does not produce ascending order across the entire concatenated result.

If you need a dataset that is filtered, deduplicated, sorted, or paginated together under a specific contract, express that requirement using an appropriate query.

## 8. Creating Domain Result Types Using Streamable

A wrapper can be used to place operations related to a set of tickets onto a meaningfully named type.

```java
import java.util.Iterator;
import java.util.Objects;

import org.springframework.data.util.Streamable;

public final class Tickets implements Streamable<Ticket> {

    private final Streamable<Ticket> source;

    public Tickets(Streamable<Ticket> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public Iterator<Ticket> iterator() {
        return source.iterator();
    }

    public Streamable<Long> ids() {
        return source.map(Ticket::getId);
    }

    public Tickets inQueue(String queueCode) {
        Objects.requireNonNull(queueCode, "queueCode");

        return new Tickets(
            source.filter(ticket ->
                queueCode.equals(ticket.getQueueCode())
            )
        );
    }
}
```

In modules supporting this wrapper mechanism, the repository can declare:

```java
Tickets findTicketsByStatus(TicketStatus status);
```

The wrapper implements `Streamable` and has a constructor accepting a `Streamable`. Besides a constructor, the general mechanism also supports static factory methods named `of` or `valueOf` with the appropriate argument. See [Spring Data Commons — Returning Custom Streamable Wrapper Types](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.collections-and-iterables.streamable-wrapper).

Callers can write:

```java
List<Long> ids = repository
    .findTicketsByStatus(TicketStatus.OPEN)
    .inQueue("SUPPORT")
    .ids()
    .toList();
```

`inQueue` on the wrapper is still Java-side processing over the source. It does not become a query condition merely because the wrapper is returned from a repository.

This wrapper organizes behaviors for a result set; it does not add database streaming mechanisms or resource-closing responsibilities that `Streamable` does not specify.

## 9. Choosing a Result Type Based on Actual Needs

| Need | Option to consider |
| --- | --- |
| Controlled-size result set wanting convenient map/filter | `Streamable<T>`. |
| Sequential processing with a streaming source supported by the module | `Stream<T>`, with explicit consumption and resource-closing scope. |
| Retaining full results for repeated access as a collection | `List<T>` or an appropriate wrapper. |
| Partial traversal while knowing if a next chunk exists | `Slice<T>` with `Pageable`, if supported by the module. |
| Total element count and total pages | `Page<T>`, also weighing the cost of computing totals. |
| Reactive processing flow | The module's reactive API, not inferred from Java Stream. |

`Stream<T>` is Java's synchronous pull mechanism. It does not turn repository operations into asynchronous or non-blocking ones.

Similarly, calling `parallel()` does not create a reactive repository. With sources tied to persistence resources, adhere to the threading contract of that resource; do not arbitrarily move cursor reads across multiple threads expecting speedup.

For long-running jobs, also weigh transaction and connection hold times. Reading in chunks can be a better option than keeping one resource open throughout the entire process, depending on consistency requirements and store capabilities.

## 10. Common Errors and How to Identify Them

| Symptom | What to check |
| --- | --- |
| Stream cannot be read after service returns | Do the transaction scope and resource lifecycle cover consumption time? |
| Stream already operated upon or closed error | Was there an earlier terminal operation or did execution exit the resource block? |
| Resources not released after partial processing | Is the Stream closed on all exit paths, including exceptions and early termination? |
| Using Stream yet memory still grows | Is there full collection, stateful operations, buffering, or retained entities? |
| Streamable still loads large amounts of data | Is pipeline creation being mistaken for a store streaming guarantee? |
| Duplicates or unexpected order after `and` | Are sources being concatenated while expecting deduplication and combined sorting? |
| Java-side filter while query fetches too much | Should the condition be pushed into the repository query? |

If a module does not support query methods returning `Stream`, choose a result type or reading strategy that the module supports. Do not modify SQL syntax merely assuming every streaming query method must work identically.

## 11. Practice with a Small Result Set

Suppose the data has:

| id | status | priority | queueCode |
| --- | --- | --- | --- |
| 101 | OPEN | LOW | SUPPORT |
| 102 | CLOSED | HIGH | BILLING |
| 103 | OPEN | HIGH | SUPPORT |

### Exercise 1: Traversing a Query Stream

Call `streamByStatusOrderByIdAsc(OPEN)` and process inside `try-with-resources`.

The observed order should be 101 then 103. After the terminal operation, do not reuse the same Stream to count a second time.

With JPA, place both the query call and consumption inside the same active transaction as in the service example.

### Exercise 2: Concatenating Two Streamable Results

Fetch:

```text
OPEN, ascending ID order -> 101, 103
HIGH, ascending ID order -> 102, 103
```

Concatenating with `and` yields:

```text
101, 103, 102, 103
```

There are four element positions, even though there are only three distinct IDs. If the requirement is a deduplicated set of tickets, specify how to express that set and the appropriate identity semantics.

### Exercise 3: Separating Where Work Executes

Given:

```java
repository.findByStatusOrderByIdAsc(TicketStatus.OPEN)
    .filter(ticket -> "SUPPORT".equals(ticket.getQueueCode()))
    .map(Ticket::getId)
    .toList();
```

identify:

1. Which condition does the query method name ask the store to apply?
2. Which condition runs on the Java side?
3. Does mapping to ID automatically make the query select only the ID column?
4. Is the final result being collected into a List?

In the example, the query method requests status OPEN and ID ordering. Queue filtering and ID mapping are Java-side processing on the result; the final List holds all collected IDs.

When applying this to large datasets, verify the module's actual data retrieval mechanism, resource scope, and how much data each step retains, instead of deciding solely based on the names `Stream` or `Streamable`.
