# Stream<T>, Lazy Evaluation, and Database Resources

## Lesson Objectives

A repository method returning `Stream<T>` can allow an application to process results incrementally, while simultaneously holding data store resources throughout the read operation. A sound design needs to answer three questions: when is the data read, who closes the stream, and until when do the resources remain valid.

After this lesson, you will be able to:

- Distinguish a stream created from a collection from a stream provided by a repository query.
- Explain lazy evaluation of a Java pipeline and the limits of that concept at the database layer.
- Consume and close streams within an appropriate resource and transaction scope.
- Identify operations that increase memory usage or prolong connection retention.
- Choose an approach based on the actual capabilities of the Spring Data module in use.

This lesson belongs to the **Streams and Wrappers** chapter of the **SPRING_DATA_COMMONS** module. The focus is on the repository contract and how to use shared return types. Details specific to JPA, cursors, or drivers are noted within their respective scope; Commons does not make every data store behave identically.

## 1. A Stream Is a Processing Pipeline, Not a List

`java.util.stream.Stream<T>` represents a sequence of elements flowing through transformations. It is not a collection for random access by index or repeated traversal.

It is important to distinguish between two ways of obtaining a stream:

```java
List<Invoice> invoices = repository.findByTenantId(tenantId);
Stream<Invoice> stream = invoices.stream();
```

and:

```java
Stream<Invoice> stream =
        repository.findByTenantIdAndStatusAndCurrencyOrderByIdAsc(
                tenantId, "OPEN", currency);
```

In the first snippet, the repository has already returned a `List`. Calling `stream()` only creates a pipeline over that list's data; it does not turn the executed query into an incremental cursor.

In the second snippet, the repository method is declared to return `Stream<Invoice>`. When the module supports it, iteration can use the store's incremental reading mechanism. Not every Spring Data module supports this return type. See [Spring Data Commons streaming query contract](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.query-streaming).

### 1.1. Similar-Looking Types with Different Contracts

| Type or creation pattern | Meaning to understand |
| --- | --- |
| `List<T>` | The result is a collection; the list can be traversed again |
| `list.stream()` | Java pipeline over an already-received collection |
| Repository returning `Stream<T>` | The result may be backed by query resources; the caller must manage closing |
| `Streamable<T>` | Spring Data utility abstraction for iterable results; the name does not guarantee a database cursor |
| `Flux<T>` from a reactive repository | Separate reactive contract requiring the corresponding reactive module and infrastructure |

Do not infer database streaming characteristics solely from the fact that an object has a `stream()` method. You must check both the query method's return type and the underlying implementation.

## 2. At Which Layer Does Lazy Evaluation Happen?

A pipeline typically has three parts:

```text
Data source
    → intermediate operations: filter, map, limit...
    → terminal operation: forEach, collect, reduce, findFirst...
```

Pure Java example:

```java
import java.util.stream.Stream;

Stream<String> pipeline = Stream.of("a", "bb", "ccc")
        .filter(value -> value.length() >= 2)
        .map(String::toUpperCase);

// No request to traverse the pipeline yet.

try (Stream<String> values = pipeline) {
    values.forEach(System.out::println);
}
```

Output:

```text
BB
CCC
```

Intermediate operations describe the processing. Only when the terminal operation begins consuming does the pipeline perform the necessary computation on the source. `limit` is an intermediate operation that can short-circuit; `findFirst` is a terminal operation that can terminate early. These are the semantics of Java Streams, described in the [java.util.stream package documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/package-summary.html).

### 2.1. A Lazy Pipeline Does Not Mean the Database Has Not Been Accessed

With a stream from a repository, there are at least two distinct milestones:

1. Calling the repository to create or execute the query and receive a result source.
2. Traversing the result source and applying the Java pipeline.

The store, persistence provider, and driver decide when to send the query, open a cursor, fetch the initial batch, or buffer data. There is no universal rule that SQL is only sent when `forEach` is called.

Therefore, even before a terminal operation is invoked, a received stream may already hold resources that must be closed.

### 2.2. Reading Element by Element in Java Does Not Mean One Network Round Trip per Element

Suppose the application processes 10,000 invoices sequentially. The driver may fetch multiple rows in a single batch and then supply them to Java one row at a time.

You must distinguish between:

- The number of elements the pipeline has processed.
- The number of rows the driver has loaded into its buffer.
- The number of rows the database had to read or sort.
- The number of network round trips.

These four numbers can differ significantly. A pipeline processing only ten elements does not prove that the database only performed work corresponding to ten rows.

## 3. Ownership Rule: If You Receive a Resource-Backed Stream, You Must Close It

A query stream may wrap a cursor and store-specific resources. The default usage pattern should be `try-with-resources`:

```java
try (Stream<Invoice> invoices =
        repository.findByTenantIdAndStatusAndCurrencyOrderByIdAsc(
                tenantId, "OPEN", currency)) {

    invoices.forEach(this::process);
}
```

The `try` scope clearly indicates where consumption is permitted and where resource ownership ends. When the stream closes, the infrastructure gets the chance to release query resources; returning the connection to the pool still depends on the transaction scope and connection management mechanism.

### 3.1. A Terminal Operation Does Not Replace close()

Consuming everything with `forEach`, computing `count`, or retrieving a result from `findFirst` does not automatically invoke `close()` for every stream source.

Example requiring close management even when taking only one element:

```java
try (Stream<Invoice> invoices =
        repository.findByTenantIdAndStatusAndCurrencyOrderByIdAsc(
                tenantId, "OPEN", currency)) {

    Optional<Invoice> first = invoices.findFirst();
    first.ifPresent(this::process);
}
```

Cases with no matching invoices also go through the same close mechanism. Do not omit `try-with-resources` simply because you assume the result will be empty or the pipeline usually finishes early.

Java `Stream` implements `AutoCloseable`; streams backed by resources must be closed after use. See [Java's Stream contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html).

### 3.2. Exceptions Must Not Bypass Resource Release

If `process` throws an exception, `try-with-resources` still closes the stream when exiting the block. Closing the stream handles the data source lifecycle; it does not mean the business operation succeeded.

Do not place `close()` only at the end of the happy path:

```java
// Not suitable for a resource-backed stream:
Stream<Invoice> invoices =
        repository.findByTenantIdAndStatusAndCurrencyOrderByIdAsc(
                tenantId, "OPEN", currency);

invoices.forEach(this::process); // If an error occurs, the close call below is skipped.
invoices.close();
```

### 3.3. A Stream Can Only Be Consumed Once

After a terminal operation has been executed, do not reuse the same pipeline:

```java
// Incorrect usage lifecycle:
long total = invoices.count();
invoices.forEach(this::process);
```

If you need both the count and result processing, design a suitable single-pass workflow or use a separate count query. Two independent queries also need to be evaluated for consistency when data changes.

Do not treat a `Stream<T>` variable as a cached collection to be shared across multiple places.

## 4. Example: Exporting Invoices Within a Clear Resource Scope

This section illustrates an **imperative Spring Data JPA** application with configured repository, transaction manager, and `Invoice` entity. Java uses language level 17 to declare a record.

Domain model:

```text
Invoice
├── id: Long
├── tenantId: String
├── status: String
├── currency: String
└── amount: BigDecimal
```

Assume the entity is validly mapped, has corresponding getters, and the exported properties are non-null. The query fetches only `OPEN` invoices for the specified tenant and currency.

### 4.1. Declaring the Query Method

```java
import java.util.stream.Stream;

import org.springframework.data.repository.Repository;

public interface InvoiceRepository extends Repository<Invoice, Long> {

    Stream<Invoice> findByTenantIdAndStatusAndCurrencyOrderByIdAsc(
            String tenantId,
            String status,
            String currency);
}
```

`Repository` is the common abstraction. How the query is generated and how the stream is provided are handled by the JPA module in this example.

Filters reside in the query method, while `OrderByIdAsc` defines the ordering of the result source. Do not rely on natural storage order to determine export order.

### 4.2. Decoupling Export Data from the Entity

```java
import java.math.BigDecimal;

public record InvoiceLine(
        Long id,
        String currency,
        BigDecimal amount) {

    public static InvoiceLine from(Invoice invoice) {
        return new InvoiceLine(
                invoice.getId(),
                invoice.getCurrency(),
                invoice.getAmount());
    }
}
```

The DTO contains only the values needed for export. Do not put lazy association proxies into a DTO and expect them to remain readable after the persistence context has ended.

### 4.3. Consuming Inside a Service

```java
import java.util.Objects;
import java.util.function.Consumer;
import java.util.stream.Stream;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InvoiceExportService {

    private final InvoiceRepository repository;

    public InvoiceExportService(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public void exportOpen(
            String tenantId,
            String currency,
            Consumer<InvoiceLine> sink) {

        Objects.requireNonNull(sink, "sink");

        try (Stream<Invoice> invoices =
                repository
                        .findByTenantIdAndStatusAndCurrencyOrderByIdAsc(
                                tenantId, "OPEN", currency)) {

            invoices.map(InvoiceLine::from)
                    .forEachOrdered(sink);
        }
    }
}
```

Contract of the example:

- The tenant is determined by the application layer and passed into the query.
- The caller invokes the service through a Spring bean with active transaction interception.
- `sink` processes each DTO synchronously before returning control.
- The service owns the repository stream and closes it.
- The caller owns the resources of `sink`, such as an export file writer.
- Errors from `sink` propagate out; the example does not silently skip an invoice.

`forEachOrdered` respects the stream's encounter order if one exists. The example source declares sorting by id; do not use Java operators to replace the query's sorting requirement.

This is a lifecycle structure, not a guarantee that every large export uses constant memory. The impact of entities and the persistence context is examined in a later section.

## 5. The Transaction Must Cover Consumption, Not Just Stream Creation

With JPA in the example above, the service holds the transaction while opening, traversing, and closing the stream:

```text
Begin transaction
    → call repository
    → receive stream
    → traverse, map, pass data to sink
    → close stream
End transaction
```

Application-declared query methods in Spring Data JPA do not automatically inherit all default transaction configurations of inherited CRUD methods. Placing the boundary at the service expresses the unit of work. See [Spring Data JPA transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html).

### 5.1. Pitfall: Returning a Stream Outside the Service

```java
@Transactional(readOnly = true)
public Stream<Invoice> openInvoices(String tenantId, String currency) {
    return repository
            .findByTenantIdAndStatusAndCurrencyOrderByIdAsc(
                    tenantId, "OPEN", currency);
}
```

If this call's transaction is the outermost transaction, it ends when the method returns. The caller receives an unconsumed pipeline, while the data source may no longer be valid when the caller starts iterating.

Placing `@Transactional` only on the repository method also does not automatically extend the transaction until the caller finishes using the returned object.

An API that intentionally transfers stream ownership to the caller can still be designed, but it must specify both the resource scope and the transaction that needs to be maintained. Merely adding a comment saying "caller must close" does not solve the transaction lifecycle.

### 5.2. Pitfall: Returning a Pipeline from a Closed Block

```java
// Wrong: the source is closed before the caller consumes it.
public Stream<InvoiceLine> openLines(
        String tenantId, String currency) {

    try (Stream<Invoice> invoices =
            repository
                    .findByTenantIdAndStatusAndCurrencyOrderByIdAsc(
                            tenantId, "OPEN", currency)) {

        return invoices.map(InvoiceLine::from);
    }
}
```

`map` does not immediately detach data from the source. The returned object still depends on the pipeline that has just been closed.

If you need to return data independent of the source, you can materialize an **appropriately bounded** result set into DTOs inside the resource scope. For large datasets, consider synchronous processing via a callback or splitting the work into windows.

### 5.3. Annotations Must Be Enforced by Spring Infrastructure

In standard proxy mode, one method on the same object directly calling another method on itself does not trigger new transaction interception.

For example, adding `@Transactional` to `exportOpen` and then calling `this.exportOpen(...)` from a non-transactional method does not produce the same effect as calling through the proxy.

Ensure transaction configuration is active and calls cross the appropriate bean boundary. See [how Spring applies @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

## 6. Java Pipelines Do Not Automatically Become Store Queries

Consider two intents:

```java
// Query already restricted by tenant, status, and currency.
repository.findByTenantIdAndStatusAndCurrencyOrderByIdAsc(
        tenantId, "OPEN", currency);
```

and:

```java
// Suppose this is a stream from a broader-scoped query.
invoices.filter(invoice -> "OPEN".equals(invoice.getStatus()))
        .filter(invoice -> currency.equals(invoice.getCurrency()))
        .limit(100);
```

The lambdas in `filter` run inside the Java pipeline. Spring Data does not automatically translate them into derived query or JPQL predicates.

With the second approach, the application might have to receive many invoices before finding 100 matching ones. The driver may also have fetched additional data before the pipeline stops.

| Requirement | Where should it be expressed when the store supports it? |
| --- | --- |
| Tenant scope | Query condition |
| Invoice status | Query condition |
| Selecting only certain columns | Query projection or field selection |
| Result ordering | Query sorting |
| Limiting result count | Module-supported limit/paging mechanism |
| Transforming data to export format | Application layer after reading |

Pushing appropriate conditions down to the store reduces the data transferred. Format conversion, content encoding, or assembling a presentation value can still be legitimate responsibilities of the Java pipeline.

Do not use Java-side filtering as a tenant isolation boundary. Querying the exact scope directly at the source also avoids bringing another tenant's data into the processing flow.

### 6.1. Java limit and Query Limiting Are Different Things

`stream.limit(100)` limits the number of elements that continue through the pipeline. It does not carry a contract of "put a limit of 100 on the database query".

If the business logic only needs a small count, use the limiting mechanism supported by the module directly in the query. Do not blindly combine `Limit`, `Pageable`, or query keywords across all stores without verifying their respective contracts.

### 6.2. Java sorted Does Not Create a Database Index

Calling:

```java
invoices.sorted(Comparator.comparing(Invoice::getAmount))
        .limit(100)
        .forEach(this::process);
```

may have to consume and retain many elements in order to determine the 100 smallest invoices in the entire source. The operation looks concise, but it loses row-by-row processing with a small buffer.

If you need the 100 smallest invoices, express the sort and limit requirements in the query, and evaluate appropriate indexes and execution plans.

## 7. Streaming Does Not Automatically Guarantee O(1) Memory

Memory must be examined across multiple layers:

| Layer | Examples of retained data |
| --- | --- |
| Driver | Data batches or result set buffers |
| Persistence provider | Managed entities and persistence context tracking metadata |
| Pipeline | Stateful operations such as `sorted`, `distinct` |
| Application | Collected lists, export buffers, work queues |

### 7.1. Collecting All Results Defeats the Benefit at the Output

```java
try (Stream<Invoice> invoices = openQuery()) {
    List<Invoice> all = invoices.collect(Collectors.toList());
}
```

The source may be read incrementally, yet the `all` variable still holds all elements. If the goal is exporting a large file, consuming row by row directly is usually more suitable than building a massive list.

`openQuery()` in the illustrative snippet represents a query-opening method with a defined resource contract; it is not a built-in Spring Data API.

### 7.2. JPA Entities May Be Retained by the Persistence Context

When streaming entities, the fact that the application does not add entities to a `List` does not prove those entities have been removed from memory. The persistence context may continue managing them for the lifetime of the transaction.

Design directions to consider depending on the provider:

- Query for supported DTOs or scalar projections, avoiding unnecessary entity materialization.
- Split work into units with a bounded persistence context scope.
- Use provider-appropriate cursor/stream APIs and read configurations when needed.

Do not arbitrarily scatter `clear()` or detach calls inside a transaction that has other ongoing work. Changing entity management state must align with a specific design, especially when unflushed changes exist.

### 7.3. Fetch Size Does Not Mean Total Result Limit

Fetch size generally relates to how the driver retrieves data in batches; it does not mean the query can return at most that many rows.

Configuration effectiveness depends on the database, driver, and provider. There is no universal fetch size value that Commons guarantees will enable efficient streaming across all systems.

Observe actual memory usage, read throughput, and connection hold time instead of merely checking the `Stream<T>` signature.

## 8. Threads, Parallelism, and Reactive Are Different Decisions

An imperative query stream is normally consumed synchronously on the calling thread. Switching to parallel does not automatically create multiple independent cursors or split the query for the database.

```java
// Do not use as a default way to speed up JPA queries.
invoices.parallel().forEach(this::process);
```

With JPA, the persistence context and transaction are bound to the execution context and must be preserved properly. Processing entities on threads outside the appropriate scope can cause errors or unsafe behavior.

Similarly, handing an open stream off to an executor and letting the service return detaches traversal from the scope where the resource was opened.

If work needs to run in the background, design the worker to open and consume the query within its own resource scope. If parallel CPU processing is needed, you can split finite DTO batches and process them independently while controlling queue size.

Java `Stream<T>` also does not provide a backpressure contract or non-blocking I/O like a reactive repository. Wrapping a blocking stream into a reactive type does not automatically turn the driver and query source into reactive ones.

## 9. Long Transactions and Slow Consumers

Suppose an export has 300,000 rows, and `sink` sends each row over a slow network service. The stream can keep query resources open for the entire wait duration.

Costs to evaluate from this design:

- Connections can be held for a long time, reducing the number of connections available for other requests.
- Long-running transactions can increase version management overhead or affect locks, depending on the database and isolation level.
- The cursor or transaction may time out before processing finishes.
- A failure near the last row makes restarting from scratch expensive.

`readOnly = true` is a transaction configuration setting, not a guarantee that the transaction holds no resources or that data is always an immutable snapshot.

When work needs pauses between batches, resumption after failure, or decoupling from client speed, finite pages/windows can be used. Keyset scrolling is an option when the module supports it and ordering meets requirements. This approach requires designing a resumption checkpoint; it does not appear automatically from a Java Stream.

The core difference:

```text
Resource stream:
    keeps a source open during traversal

Windowed reading:
    fetch a finite batch
    → end the batch read scope
    → process
    → fetch next batch
```

Each approach has its own consistency requirements and costs; choose according to the actual unit of work.

## 10. Mid-Stream Failures: Resource Closing and Business Recovery

Suppose the service has transferred 700 rows to a file and row 701 encounters a conversion error.

`try-with-resources` guarantees that closing executes upon exiting the scope. However, the 700 already-written rows do not disappear simply because the database transaction rolls back.

Similarly, if `sink` has called an external service, a JPA transaction does not automatically undo the effect on that service.

You must distinguish between:

| Concern | What must be designed |
| --- | --- |
| Releasing query resources | Closing the stream in the right scope |
| Finalizing an export file | Temporary file mechanism, completion marker, or appropriate result replacement |
| Retrying after failure | Idempotency keys or a way to identify already-processed elements |
| Resuming a large job | Checkpoints and stable ordering matching the chosen reading mechanism |
| Re-reading the same dataset | Requirements for point-in-time, snapshot, or isolation |

Do not assume retrying the entire pipeline is safe by default. A subsequent query may see different data, while pre-error output still exists.

This is also why the `Consumer<InvoiceLine>` example needs a clear contract: it processes synchronously, while undoing output is the responsibility of the export workflow.

## 11. Common Capabilities vs. Data Store-Specific Details

| Context | What can be applied from this lesson | What must be verified separately |
| --- | --- | --- |
| Imperative repository supporting `Stream<T>` | Stream ownership, resource closing, and single consumption | Query execution mechanics and underlying resources |
| Spring Data JPA | Service and transaction boundaries in the example | Provider, driver, fetch behavior, persistence context |
| Imperative Spring Data MongoDB | Supports query methods returning Stream that read and convert during traversal | Cursor lifecycle, session, and appropriate configuration |
| Module not supporting Stream-returning queries | Java pipeline knowledge remains useful | Choosing a return type or reading API supported by the module |
| Reactive repository | Lifecycle design according to reactive APIs | Subscription, cancellation, and the module's reactive infrastructure |

Spring Data MongoDB has an example query method `Stream<Person> findAllBy()` to read and convert elements during traversal. This is a capability of that specific module, not proof that every repository uses the same mechanism. See [Spring Data MongoDB query methods](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/query-methods.html).

Do not apply the JPA example's transaction requirement verbatim to every document store. Conversely, do not omit the required transaction in a JPA application just because another store can use cursors outside a JPA-style transaction.

## 12. Practicing Lifecycle Observation

The scenarios below help distinguish between a pipeline producing output and resources being managed properly.

| Scenario | What to observe |
| --- | --- |
| Query returns no elements | Close scope still executes |
| Reading all results | Query resources are released after exiting scope |
| Calling only `findFirst` | Stream is still closed even with unconsumed data remaining |
| Callback throws an exception | Close step still runs, error is not swallowed |
| Service returns stream and transaction ends | Identify lifecycle error when caller begins traversal |
| Switching to `collect(toList())` on large data | Distinguish incremental source from output memory |
| Slow-processing sink | Monitor connection and transaction hold duration |
| Accessing entity associations in `map` | Observe secondary queries and extra loaded data |

### 12.1. Simulating the Close Mechanism in Plain Java

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.stream.Stream;

AtomicBoolean closed = new AtomicBoolean(false);
Optional<Integer> first;

try (Stream<Integer> numbers = Stream.of(10, 20, 30)
        .onClose(() -> closed.set(true))) {

    first = numbers.findFirst();
}

System.out.println(first.orElseThrow()); // 10
System.out.println(closed.get());        // true
```

This example shows `onClose` being invoked when the stream is closed. It illustrates the resource structure, not proof that a database driver has closed a cursor properly.

The contract for close handlers is defined in [BaseStream.onClose and BaseStream.close](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/BaseStream.html). For database integration, observe using appropriate provider, driver, or connection pool tools.

## 13. Self-Check Questions

### Question 1: Converting a List to a Stream

An application calls a repository returning `List<Invoice>`, then calls `list.stream()`. Does this make the database return data via a cursor instead of the received list?

**Answer:** No. The pipeline is created over an already-fetched collection. To use a streaming query, you must have an API and implementation from a supporting module.

### Question 2: No Terminal Operation Yet

A stream has been received from a repository, but `forEach` has not been called yet. Can closing be skipped because "the query hasn't run yet"?

**Answer:** No. Java pipeline laziness does not guarantee database resources have not been opened. A received stream must be inside a close-management scope.

### Question 3: Taking Only the First Element

`findFirst()` has already returned a result. Is `try-with-resources` still needed?

**Answer:** Yes, for resource-backed streams. Early termination of consumption does not replace closing the source.

### Question 4: Service with @Transactional

A transactional service returns `Stream<Invoice>`, and the controller iterates over it. Is that annotation sufficient?

**Answer:** No. If the transaction ends when the service returns, iteration happens outside the required scope. Consume inside the unit of work or explicitly design the scope the caller maintains.

### Question 5: Limiting to 100 Rows

Does the pipeline `filter(...).limit(100)` guarantee the database query only reads 100 matching rows?

**Answer:** No. Filter and limit are running in Java; the store may have to supply far more data. Express appropriate conditions and limits at the query level when supported.

### Question 6: Is Not Holding a List Enough to Save Memory?

If an application only runs `forEach` over entities, can it assert that memory will not grow with the number of rows?

**Answer:** No. You must account for driver buffers, the persistence context, pipeline state, and data retained by the callback.

### Question 7: Rollback and External Output

Row 701 fails after 700 rows were already sent to another system. Does a transaction rollback automatically delete those 700 rows?

**Answer:** No. Closing the stream and rolling back the database do not automatically undo external effects. The workflow needs its own recovery or idempotency policy.

## Key Takeaways

- A stream from a repository may be backed by open resources; use an explicit close scope.
- Pipeline laziness does not determine the exact query execution time or how the driver fetches data.
- Consume while the required resources and transaction are still active.
- Place filters, sorting, projections, and limits at the query layer when appropriate; Java pipelines are not automatically translated into queries.
- Evaluate memory across the driver, persistence context, pipeline, and output.
- Choose streaming, windowed reading, or reactive approaches based on module capabilities and task requirements.
