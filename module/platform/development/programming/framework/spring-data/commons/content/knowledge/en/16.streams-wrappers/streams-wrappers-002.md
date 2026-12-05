# Closing a Stream with try-with-resources

## 1. Why Does a Query Stream Need to Be Closed?

In Spring Data, a query method can return `Stream<T>` so the application can consume results via a Java pipeline. Depending on the data store module and query implementation, the stream may be bound to a cursor, JDBC result, session, or other data access resource. The lifecycle of those resources can outlive the repository method's return.

Therefore, receiving a `Stream` object does not mean the query is finished in terms of resource management. The caller must define where the stream is consumed and where it is closed.

The basic usage pattern is:

```java
try (Stream<PurchaseOrder> orders = repository.findByStatus(status)) {
    orders.forEach(this::handle);
}
```

`try-with-resources` guarantees that `close()` is called when exiting the `try` block in normal Java execution flow, including when processing throws an exception or terminates early. This is a resource lifecycle guarantee; it does not by itself guarantee exactly-once data processing.

Within the scope of **SPRING_DATA_COMMONS**, `Stream` is a Java type integrated into the repository abstraction. Commons does not mandate that every data store support query methods returning `Stream`, nor does it mandate how the driver fetches data. The examples below assume the module and version in use support that return type.

## 2. Understanding the Stream Contract Properly

`java.util.stream.Stream<T>` extends `BaseStream`, and `BaseStream` extends `AutoCloseable`. Therefore, a `Stream` can be declared in the resource list of `try-with-resources`.

There are two distinct responsibilities:

| Responsibility | Example | Effect |
| --- | --- | --- |
| Consuming the pipeline | `forEach`, `count`, `collect`, `findFirst` | Triggers the pipeline to perform computation or retrieve results |
| Closing the pipeline | `close()` | Runs close handlers attached to the stream and releases resources per implementation |

A terminal operation **does not automatically call `close()`**. Consuming all elements also does not replace closing the stream per the API contract.

This is easy to overlook when accustomed to streams created from in-memory data:

```java
List<String> names = Arrays.asList("An", "Bình", "Chi");
long count = names.stream().filter(name -> name.length() > 2).count();
```

A stream from a regular `List` does not hold a database cursor that needs closing. Yet the exact same type declaration `Stream<T>` can represent a query result holding resources. Do not infer resource management behavior solely from a terminal method's name.

For a result stream provided by a repository, establish an explicit lifecycle with `try-with-resources` right where the stream is received and consumed.

## 3. Syntax and Execution Order

```java
import java.util.stream.Stream;

try (Stream<PurchaseOrder> orders = repository.findByStatus(status)) {
    orders.filter(PurchaseOrder::isExportable)
          .forEach(this::handle);
}
```

The steps occur in this order:

1. Call the repository to obtain the stream.
2. If obtaining the stream succeeds, register it as a resource of the `try` block.
3. Execute the pipeline in the block body.
4. Call `orders.close()` when leaving the block.
5. Continue execution after the block, or propagate any exception outward.

If the repository call itself throws an exception before returning the stream, no `orders` resource has been successfully initialized for the `try` block to close. Releasing any resources that the repository opened before handing them over is the responsibility of that implementation.

`try-with-resources` has been available since Java 7; the Stream API since Java 8. Declaring the resource directly in parentheses as shown above works with `Stream` from Java 8 onward. Newer Java versions also allow referencing an already-declared resource variable if it is final or effectively final. Regardless of syntax, what matters is the lifetime scope of the stream.

### 3.1. Intermediate Pipelines Belong to the Same Lifecycle

Steps like `filter`, `map`, and `peek` construct the pipeline and are not terminal operations:

```java
try (Stream<PurchaseOrder> orders = repository.findByStatus(status)) {
    orders.filter(PurchaseOrder::isExportable)
          .map(PurchaseOrder::getId)
          .forEach(System.out::println);
}
```

Closing the root stream registered in `try` closes the associated pipeline per the Stream contract. There is no need to declare each result of `filter` or `map` as a separate resource just to close it repeatedly.

If the pipeline creates another independent stream or opens an additional external resource, that new resource still needs its own ownership contract. Do not assume that every resource opened inside a lambda automatically belongs to the root stream's lifecycle.

## 4. Repository and Service Example with Clear Transaction Scope

Suppose the application has a `PurchaseOrder` data type mapped by the data store module, with three properties:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Identifier assigned to the queried order |
| `status` | `String` | Status, for example `PENDING` |
| `createdAt` | `Instant` | Order creation timestamp |

The repository uses a derived query with explicit ordering:

```java
import java.time.Instant;
import java.util.stream.Stream;

import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    Stream<PurchaseOrder>
    findByStatusAndCreatedAtBeforeOrderByIdAsc(
            String status,
            Instant cutoff);
}
```

This is an illustrative repository contract. Entity mapping, dependencies, and stream query execution capability must be configured per module. A method name does not give streaming capability to a module that does not support it.

The service consumes the entire stream in a synchronous call:

```java
import java.time.Instant;
import java.util.Objects;
import java.util.function.LongConsumer;
import java.util.stream.Stream;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PendingOrderReader {

    private final PurchaseOrderRepository repository;

    public PendingOrderReader(PurchaseOrderRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    @Transactional(readOnly = true)
    public void visitIds(Instant cutoff, LongConsumer consumer) {
        Objects.requireNonNull(cutoff, "cutoff");
        Objects.requireNonNull(consumer, "consumer");

        try (Stream<PurchaseOrder> orders =
                repository.findByStatusAndCreatedAtBeforeOrderByIdAsc(
                        "PENDING", cutoff)) {

            orders.mapToLong(PurchaseOrder::getId)
                  .forEachOrdered(consumer);
        }
    }
}
```

The example assumes persisted orders have a non-null `id`. `mapToLong` creates a `LongStream` pipeline, while the root stream remains the resource closed at the end of the block.

With standard transaction management via Spring proxies, the call must go through a bean proxy with active transaction configuration. The intended processing scope is then:

```text
Begin transaction
  Obtain Stream from repository
    Iterate results
    Invoke consumer synchronously
  Close Stream on exiting try
End service method
Complete transaction
```

`try-with-resources` and transactions solve two related but distinct problems. The `try` block manages the stream lifecycle; the transaction provides the data access context required by the module. Some modules or streaming query forms require an active transaction during traversal.

`readOnly = true` expresses read-only intent and may be used by the infrastructure for implementation-specific optimizations. It does not by itself provide an immutable snapshot, bound memory, or enable driver-side cursoring.

Do not assume that a method being in the same class as an annotated method activates a transaction. In the standard Spring proxy model, self-invocation may bypass the transaction interceptor.

### 4.1. Closing a Stream Does Not Necessarily Return the Connection to the Pool Immediately

Closing the stream may release the cursor or query result resources. However, the connection may remain bound to the transaction and only return to the pool when the transaction completes.

Therefore, do not interpret `close()` as a promise that all resources tied to the entire transaction disappear immediately at the end of the `try` block. Distinguish the query result lifecycle from the transaction and connection lifecycle.

## 5. Terminal Operations Do Not Replace close

All of the following patterns require an explicit resource lifecycle if the source is a query stream:

| Pipeline | Consumption behavior | Automatically closes Stream? |
| --- | --- | --- |
| `forEach(...)` | Typically iterates all elements | No |
| `count()` | Computes result via pipeline | No |
| `collect(...)` | Collects results | No |
| `findFirst()` | Can terminate early | No |
| `anyMatch(...)` | Can terminate early | No |
| `limit(10).collect(...)` | Needs only part of the results | No |

In Java versions that have `Stream.toList()`, the same rule applies: obtaining a `List` does not mean the terminal operation called `close()` on the source stream.

A misleading example:

```java
// Missing close scope for the source stream.
List<Long> ids = repository.findByStatus("PENDING")
        .map(PurchaseOrder::getId)
        .collect(Collectors.toList());
```

Resource-managed version:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<Long> ids;

try (Stream<PurchaseOrder> orders = repository.findByStatus("PENDING")) {
    ids = orders.map(PurchaseOrder::getId)
                .collect(Collectors.toList());
}
```

Snippets using `findByStatus` assume the repository also has the corresponding declaration:

```java
Stream<PurchaseOrder> findByStatus(String status);
```

Collecting all data into a `List` still consumes memory proportional to the result count. `try-with-resources` fixes the resource lifecycle; it does not turn data collection into a constant-memory operation.

## 6. Early Termination Still Requires Closing the Stream

Suppose you only need to know whether any matching order exists:

```java
@Transactional(readOnly = true)
public boolean hasExportableOrder() {
    try (Stream<PurchaseOrder> orders =
            repository.findByStatus("PENDING")) {

        return orders.anyMatch(PurchaseOrder::isExportable);
    }
}
```

`anyMatch` can stop as soon as it finds the first matching element. The `return` statement still exits the resource block, so `close()` is called before the method actually returns the result.

Similarly, `findFirst`, `limit`, `break` in an iterator loop, or an exception from a handler are never reasons to skip closing the stream.

One point to remember: `return` only completes normally if resource closing also completes normally. If `close()` throws an exception when the block body had no error, the close exception can cause the call to fail instead of returning the expected value.

Examples using `isExportable()` assume it is a domain method on `PurchaseOrder`. If the condition can be well expressed in a query and only an existence check is needed, consider a module-supported `exists…By` query to avoid loading unnecessary data.

## 7. Exceptions During Processing vs. Exceptions During Closing

Three cases must be distinguished:

| `try` block body | `close()` | Outcome |
| --- | --- | --- |
| Succeeds | Succeeds | Continues normally |
| Throws exception | Succeeds | Exception from the block body is propagated |
| Succeeds | Throws exception | Exception from closing is propagated |
| Throws exception | Also throws exception | Exception from the block body is primary; close error is attached as suppressed |

The following plain Java example illustrates the rule without opening a database connection:

```java
import java.util.stream.Stream;

try (Stream<Integer> numbers = Stream.of(1, 2, 3)
        .onClose(() -> {
            throw new IllegalStateException("close failed");
        })) {

    numbers.forEach(number -> {
        if (number == 2) {
            throw new IllegalArgumentException("processing failed");
        }
    });

} catch (RuntimeException failure) {
    System.out.println(failure.getMessage());

    for (Throwable suppressed : failure.getSuppressed()) {
        System.out.println("suppressed: " + suppressed.getMessage());
    }
}
```

Illustrative output:

```text
processing failed
suppressed: close failed
```

The `catch` block here is only for observing the exception rule. In application code, handle or propagate errors according to the task's contract. Do not turn processing or resource-closing errors into a silent success.

Nor should you look only at a close error and conclude it was the initial cause of the task failure. When diagnosing, inspect the primary exception, underlying causes, and suppressed exceptions.

### 7.1. Why Not Just Use a Manual finally?

Resources can be managed with `try/finally`, but it is very easy to forget the case where the stream was not initialized or to let an exception from `close()` mask the original processing exception.

For resources supporting `AutoCloseable`, `try-with-resources` expresses intent directly and applies Java's standard suppressed exception rules. Usually, there is no need for an extra `close()` call in a `finally` outside the resource block.

## 8. Explicitly Define Who Owns the Stream

An easy-to-follow convention is: whichever component receives the stream from the repository and controls the entire consumption process is responsible for closing it. If an API transfers ownership to the caller, that contract must be made explicit.

| Scenario | Responsibility to define |
| --- | --- |
| Service fetches and traverses the Stream itself | Service closes within the same processing scope |
| Helper receives a Stream only for a synchronous step | Creator still manages closing, unless the contract states the helper takes ownership |
| API returns a Stream to the caller | Caller must close it, and underlying resources must remain valid until consumption |
| Converting a Stream to an Iterator | Must still retain and close the resource-owning Stream |
| Returning materialized independent data | Close the source before returning; consider payload size and lazy associations |

### 8.1. Do Not Return an Already-Closed Stream

Incorrect pattern:

```java
public Stream<PurchaseOrder> openPending() {
    try (Stream<PurchaseOrder> orders =
            repository.findByStatus("PENDING")) {
        return orders;
    }
}
```

When the method returns, the `try` block has already closed `orders`. The caller receives a stream whose lifecycle has ended. Returning `orders.filter(...)` or `orders.map(...)` from the same block does not extend the source's lifecycle either.

If you want the service to control resources, consume the results inside the service and return an independent result such as a count, aggregate, or fully prepared DTOs.

### 8.2. Do Not Let the Transaction End Before Traversal

Error-prone pattern in the standard proxy transaction model:

```java
@Transactional(readOnly = true)
public Stream<PurchaseOrder> openPending() {
    return repository.findByStatus("PENDING");
}
```

For a normal call without a live outer transaction, the method's transaction scope may end when the method returns. A caller starting traversal afterward may encounter invalid resources.

Even if the caller uses `try-with-resources`, closing properly in the caller does not revive an already-ended transaction. Put stream acquisition, traversal, and closing within an appropriate data access scope, such as the synchronous service in the earlier example.

### 8.3. An Iterator Does Not Replace the Source Closing Contract

```java
import java.util.Iterator;
import java.util.stream.Stream;

try (Stream<PurchaseOrder> orders = repository.findByStatus("PENDING")) {
    Iterator<PurchaseOrder> iterator = orders.iterator();

    while (iterator.hasNext()) {
        PurchaseOrder order = iterator.next();
        handle(order);

        if (shouldStop(order)) {
            break;
        }
    }
}
```

`handle` and `shouldStop` are illustrative business methods. After `break`, the stream is still closed when exiting the block. If you keep only the `Iterator` and lose the reference to the Stream, the caller may no longer have a clear way to close the source resource.

## 9. When There Are Multiple Resources

Resources in `try-with-resources` are initialized from left to right and closed in reverse order.

Example exporting each identifier as a line of text:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Iterator;
import java.util.stream.Stream;

@Transactional(readOnly = true)
public void writePendingIds(Path output) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
                output, StandardCharsets.UTF_8);
         Stream<PurchaseOrder> orders =
                repository.findByStatus("PENDING")) {

        Iterator<PurchaseOrder> iterator = orders.iterator();

        while (iterator.hasNext()) {
            writer.write(iterator.next().getId().toString());
            writer.newLine();
        }
    }
}
```

In the example, `writer` is opened first and `orders` is opened second. Upon exit, `orders` is closed first and then `writer`. If opening the stream fails after `writer` was successfully opened, `writer` is still closed.

This illustrates resource lifecycle ordering. Succeeding at file writing, transaction completion, and an export job are separate states. If processing fails partway through, the file may contain incomplete data; closing resources does not automatically delete the file or undo side effects that have already occurred.

Similarly, `try-with-resources` does not alter Spring's rollback policy for checked exceptions like `IOException`. If the business logic has write operations requiring rollback, the transaction policy must be designed accordingly.

## 10. Do Not Confuse Stream with Streamable and Wrappers

In the chapter on streams and wrappers, type names can sound similar while having different contracts:

| Type or source | Key point to remember |
| --- | --- |
| `Stream<T>` from a streaming-capable repository | Single-use; manage closing and resource scope |
| `collection.stream()` | Normal in-memory source holding no database cursor |
| Spring Data Commons `Streamable<T>` | Abstraction for iterating and combining data; not an open Stream |
| Custom wrapper around `Streamable` | Must understand the wrapper's contract; a wrapper name does not dictate resource lifecycle |

`Streamable` is not `AutoCloseable` merely because it has a `stream()` method. Do not put a regular `Streamable` object into a resource list expecting Java to automatically close an underlying cursor.

Conversely, wrapping an open `Stream` into an `Iterable` or another wrapper does not automatically transfer or terminate the obligation to close the source. If you design a resource-holding wrapper, the wrapper needs an explicit ownership and close contract rather than hiding the reference to the real resource.

This lesson focuses on query methods returning `Stream<T>` directly. Reactive types have their own subscription, cancellation, and resource management contracts; do not mechanically apply Java's Stream closing syntax to them.

## 11. Limitations That try-with-resources Does Not Solve

### 11.1. Does Not Guarantee Data Is Fetched Row by Row from the Server

`Stream<T>` describes how the application processes data via a pipeline. The driver or module may require fetch size, cursor, or transaction configuration to retrieve data in batches; some implementations may still materialize data upfront.

Therefore, distinguish three questions: does the API return a Stream, does the infrastructure read incrementally, and does the application retain all results? Properly closing the stream directly addresses only the resource lifecycle.

### 11.2. Does Not Bound Memory for Every Pipeline

Operations like `collect(toList())`, `sorted()`, or adding every element to an external collection can retain large amounts of data. With managed entities, some modules' persistence contexts can also cause memory to grow during traversal.

When processing very large datasets, evaluate the pipeline, result type, entity management context, and fetching strategy. When appropriate and supported by the data store, paging or windowed scrolling can provide a more controllable processing scope.

### 11.3. Does Not Make Data-Access Streams Safe for Parallel Execution

Do not casually add `.parallel()` to speed up a stream reading via a cursor or session. Those resources typically have thread affinity constraints, and thread-bound transaction contexts do not automatically propagate to parallel stream worker threads.

If parallel processing is required, separate the reading strategy, work partitioning, and per-unit transactions according to the data store's capabilities. Proper stream closing is still required, but it does not eliminate these constraints.

### 11.4. Does Not Allow Asynchronous Work to Use the Source After Closing

A synchronous callback might submit a task to an executor and return immediately. When the `forEach` loop and `try` block finish, the Stream is closed while the background task may still be running.

Do not let background tasks continue reading the iterator, source stream, or lazy associations dependent on an ended session. If later processing is needed, hand over data independent of the resource scope and design transactions appropriately in the processing unit.

### 11.5. Does Not Provide Exactly-Once Processing Guarantees

If part of the data has been sent to an external system before an error occurs, closing the Stream does not undo successful sends. Retries still require idempotency, checkpoints, or deduplication policies per task requirements.

A cleanly closed stream is good operational hygiene; it does not mean the entire business operation succeeded.

## 12. Symptoms and Diagnosis of Lifecycle Bugs

| Symptom | Possibilities to investigate | How to inspect |
| --- | --- | --- |
| Busy connection count rises after multiple calls | Unclosed query streams, long transactions, or leaks elsewhere | Check `try` scopes, transactions, and pool metrics |
| Works on small data but fails on slow traversal | Underlying resource expired, timed out, or wrong transaction scope | Compare open, traversal, close, and transaction end timestamps |
| Error when iterating a Stream returned by a service | Stream already closed or transaction ended before consumption | Check method boundaries and where the caller iterates |
| Reading partially with `findFirst` leaves resources held | Early termination without `close()` | Place the source inside `try-with-resources` |
| Both primary error and suppressed error appear | Processing failed while closing resources also failed | Read the full exception chain and suppressed exceptions |
| Heap grows even though the Stream was closed | Pipeline accumulates data or persistence context grows | Inspect objects retained during processing |
| Adding `.parallel()` causes hard-to-reproduce errors | Thread or transaction contract violation | Revert to sequential reading and review parallel design |

Do not conclude every connection issue is caused by a missing `close()`. Observe actual resources, transaction durations, and driver behavior. In particular, an already-closed stream may still sit inside an unfinished transaction.

## 13. Verification Cases for Real Integration

The following scenarios help verify lifecycle design:

1. **Empty result:** the processing block does not invoke the handler yet still closes the stream.
2. **Full traversal:** closes the source after the last element and completes the method normally.
3. **Early termination:** uses `findFirst`, `anyMatch`, or `break` while still closing the source.
4. **Handler throws exception:** does not skip closing; the primary error still propagates per contract.
5. **Source close fails:** task is not silently reported as successful; the close error is observable.
6. **Both processing and closing fail:** close error appears in suppressed exceptions.
7. **Call through Spring proxy:** transaction remains active during consumption if required by the module.
8. **Multiple consecutive calls:** resources do not grow unboundedly across both successful and failed runs.
9. **Large dataset:** verify memory, connection hold time, and how the driver fetches data.

A plain Java Stream with `onClose` is useful for demonstrating that exiting scope invokes close handlers. It does not prove that a real cursor or connection is properly managed by a data store module.

To verify actual data access characteristics, write integration tests with the module, driver, and transaction configuration in use. Connection return-to-pool timing must be evaluated against transaction boundaries, not just Stream close timing.

## 14. Self-Assessment Questions

### A. If It's Already Collected, Must It Still Be Closed?

A service calls a Stream-returning query and runs `collect(toList())`, keeping no reference to the Stream and using no `try-with-resources`.

Identify the two confused responsibilities and rewrite the processing scope. After fixing source closing, explain why memory can still grow with the element count.

### B. Only Need the First Element

A task uses `findFirst()` on a query stream. The author assumes that because only one element is read, resources are not a concern.

Explain why early stopping still requires closing the source and how to place `return` safely inside a resource block.

### C. Service Returns Stream Outward

A method annotated with `@Transactional(readOnly = true)` directly returns a Stream; the controller starts iterating after the service returns.

Identify the transaction boundary to inspect. Propose how to keep stream ownership inside the service and return independent results or process via a synchronous callback.

### D. Closing in finally

A handler throws a business error, and then a manual `close()` call in `finally` also throws an error.

Analyze the risk of masking the initial error. State the corresponding exception rule when using `try-with-resources`.

### E. Stream Closed Yet Connection Still Busy

Inside a long transaction, the application closes a Stream after a small read block but continues doing work before the method finishes.

Explain why you cannot yet conclude `close()` failed. Distinguish query result resources from a transaction-bound connection.

### F. Submitting Work to an Executor

Inside `forEach`, the program submits entities to an executor and exits the `try` block. A background task later reads a lazy association.

Identify which data or resources have escaped their valid scope. Propose how to transfer independent data and establish transactions per processing unit's requirements.

## 15. Practical Rule

When a query method returns `Stream<T>`, place stream acquisition, consumption, and closing within a scope with a clear owner. Use `try-with-resources` right in that scope, maintain a module-appropriate transaction throughout reading, and avoid letting the pipeline or iterator escape outward.

Always separate four concerns: terminal operations trigger result computation, `close()` ends the stream lifecycle, transactions manage the data access context, and business logic defines what constitutes completion and safe retry.