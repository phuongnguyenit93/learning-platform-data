# Memory Bounds When Materializing Stream Results into Collections

In the **Streams and Wrappers** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), `Stream<T>` helps express traversal over query results. However, when finishing by collecting all elements into a collection, the application still must hold all collected results in memory.

The question to solve is **how many objects remain retained simultaneously**, at which layer, and for how long. A return type containing the word "stream" does not create a heap budget for the data source, pipeline, or final result.

This lesson presents how to estimate memory, bound results, and process in batches. The concrete repository example uses Spring Data JPA; streaming, projection, and query limiting capabilities must be verified against each store module. The code uses Java 17 syntax without implying that every Spring Data application uses the same JDK version.

## 1. Stream Governs Traversal, Collection Governs Retention

Consider a source returning rows for data export:

```java
try (Stream<ExportRow> rows = repository.streamRows(tenantId)) {
    List<ExportRow> result = rows.toList();
    return result;
}
```

Even if the source reads incrementally, `result` still holds references to all collected elements. If one million rows are returned, one million result objects may have to stay alive at least until the caller finishes with the list.

A typical reference retention path:

```text
Caller
  -> List
      -> backing array or storage structure
          -> ExportRow
              -> values such as String, Instant...
```

The garbage collector cannot reclaim an object merely because a stream has traversed it if the result list still retains a reference path to that object.

If `N` is the number of collected elements and the average retained size per element is `R`, result memory typically grows as `O(N × R)`. This is a capacity model, not a guarantee about an implementation's object layout.

`Stream.toList()` returns an unmodifiable list per the Java contract. That property does not limit the number of elements or bytes in the result. See [Java Stream.toList](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html#toList()).

## 2. Separate Four Commonly Confused Limits

| Limit | What does it control? | What does it NOT guarantee? |
| --- | --- | --- |
| Query result limit | Number of rows requested from the query. | Total memory of the object graph, buffers, and multiple concurrent requests. |
| Driver fetch size | Hint for batching rows at the JDBC layer. | That the final list contains only that many elements. |
| Application batch size | Number of elements the application gathers before handing off to a processor. | That the downstream processor does not retain every batch. |
| Output collection limit | Number of elements allowed in one call's result. | That each element has a fixed or small size. |

According to [JDBC Statement.setFetchSize](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html#setFetchSize(int)), fetch size is a hint to the driver. How the driver applies it still depends on configuration and database type.

For example, the source returns 100,000 rows, fetch size is 500, and the code finishes with `toList()`. Multiple fetch batches still accumulate into a 100,000-element list.

Conversely, a 500-row batch only bounds the working collection if previous batches are released from every reference holder.

## 3. Estimating a Budget by Live Objects

A pragmatic model for a data-reading task is:

```text
Peak additional memory
  ≈ retained result objects
  + collection structure and slack capacity
  + source data or persistence context not already counted above
  + output queues and buffers
  + intermediate structures, temporary copies
```

When an entity is present in both a list and the persistence context, do not double-count the size of the same object. What must be added are the other distinct objects or metadata that remain alive.

Suppose the object graph owned per row takes **1 KiB** on average, excluding the reference slot in the list. These are hypothetical numbers for calculation:

| Row count | Object graphs of the rows alone |
| ---: | ---: |
| 10,000 | About 9.8 MiB. |
| 100,000 | About 97.7 MiB. |
| 1,000,000 | About 976.6 MiB. |

In the table, `1 KiB = 1,024 bytes`, `1 MiB = 1,048,576 bytes`. Assuming an additional 8 bytes per reference slot, one million slots require roughly another 7.6 MiB. Actual reference size depends on the JVM and configuration; do not treat this hypothetical figure as a Java constant.

The application also needs heap for other requests, caches, and active work. If total heap is 256 MiB, that does not mean a single export request can consume the full 256 MiB.

An initial row limit can be chosen by:

```text
Initial maxRows
  ≤ result memory budget
    / estimated cost per row
```

Afterward, adjust for large elements, overhead, and concurrency. An unusually long text field can invalidate average-size assumptions.

## 4. Choose Output Data Before Choosing a Collector

Suppose the JPA entity `AuditEvent` is mapped with `id`, `tenantId`, `createdAt`, `action`, and another large content field. The export needs only three output fields:

```java
package example.audit;

import java.time.Instant;

public record ExportRow(
    Long id,
    Instant createdAt,
    String action
) {}
```

A JPA repository can declare an explicit DTO query:

```java
package example.audit;

import java.util.stream.Stream;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface AuditExportRepository
        extends Repository<AuditEvent, Long> {

    @Query("""
        select new example.audit.ExportRow(
            e.id, e.createdAt, e.action
        )
        from AuditEvent e
        where e.tenantId = :tenantId
        order by e.id
        """)
    Stream<ExportRow> streamRows(
        @Param("tenantId") String tenantId
    );
}
```

This uses JPQL and Spring Data JPA annotations. The constructor expression uses the DTO's fully qualified name and matching constructor. Entity configuration, repository scanning, and transaction manager setup are assumed to be in place.

Projections select only the required fields instead of fetching the entire aggregate. See [Spring Data JPA: Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html).

In the example, the DTO holds no reference to the entity or the large content field excluded from the query. Nevertheless, `action` still has variable size. One million small DTOs can still blow the budget if collected into a single list.

## 5. Collecting Bounded Results and Reporting Overflows Explicitly

There are two distinct contracts:

- **Take at most K rows:** return a partial result per a documented rule.
- **Return full results only if there are at most K rows:** if exceeding K, fail or require switching to another retrieval strategy.

Do not use `limit(K)` and return the result as if it were the complete dataset when the caller expects the second contract.

The helper below implements the "complete or fail on limit" contract. The helper does not close the stream; the caller owns the source and must close it.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public final class BoundedStreams {

    private BoundedStreams() {}

    public static <T> List<T> collectAtMost(
        Stream<? extends T> source,
        int maxRows
    ) {
        Objects.requireNonNull(source, "source");

        if (maxRows <= 0) {
            throw new IllegalArgumentException(
                "maxRows must be positive"
            );
        }

        List<T> result = new ArrayList<>(
            Math.min(maxRows, 256)
        );
        Iterator<? extends T> iterator = source.iterator();

        while (iterator.hasNext()) {
            if (result.size() == maxRows) {
                throw new ResultLimitExceededException(maxRows);
            }

            result.add(iterator.next());
        }

        return result;
    }

    public static final class ResultLimitExceededException
            extends RuntimeException {

        public ResultLimitExceededException(int maxRows) {
            super("Result exceeds " + maxRows + " rows");
        }
    }
}
```

Algorithm behavior:

| Source element count | Result |
| --- | --- |
| Fewer than K | Returns all elements. |
| Equal to K | Checks that the source is exhausted, then returns the K-element list. |
| Greater than K | Upon seeing another element after retaining K rows, throws an error. |

The list inside the helper never holds more than K elements. Calling `hasNext()` to check for another element may cause the source to fetch additional data or retain its own buffer; bounding the list does not bound every source layer.

The helper also depends on the input pipeline. If the caller passes `source.sorted(...)`, creating an iterator does not eliminate the memory required by sorting during traversal.

### Enforcing the Limit in the Service

The following example uses the DTO and repository from the previous section; the helper is placed in an importable package accordingly:

```java
import java.util.List;
import java.util.stream.Stream;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuditExportService {

    private static final int MAX_ROWS_IN_RESPONSE = 5_000;

    private final AuditExportRepository repository;

    public AuditExportService(AuditExportRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<ExportRow> loadSmallExport(String tenantId) {
        try (Stream<ExportRow> rows =
                 repository.streamRows(tenantId)) {

            return BoundedStreams.collectAtMost(
                rows,
                MAX_ROWS_IN_RESPONSE
            );
        }
    }
}
```

The 5,000 limit is an example of a service-side policy, not a universal value to apply to every system. Do not let callers pick an arbitrarily huge limit and assume the helper still protects the memory budget.

If the limit is exceeded, the stream closes when exiting the `try` block. The method does not silently return the first 5,000 rows as if they were a complete export.

This limit bounds the number of objects in the result. For a tighter byte budget, also control field sizes, large payloads, and actual overhead.

## 6. Do Not Build a Full Collection Just to Check the Limit

The following design checks too late:

```java
List<ExportRow> result = rows.toList();

if (result.size() > maxRows) {
    throw new IllegalStateException("Too many rows");
}
```

All elements have already been collected before the check runs. If collection runs out of memory, the condition afterward never gets a chance to execute.

A preceding count query does not guarantee safety either: data can change between counting and fetching, and row count does not reflect per-row size. Counting can serve business logic, yet accumulation still needs bounding at the collection site.

When the module supports it, you can ask the query to return at most K + 1 rows to detect overflow beyond K. Preserve the same filters, ordering, and result contract; how the limit is expressed depends on store capabilities. With bounded integers, also avoid overflow when computing K + 1.

Limiting at the query avoids requesting an oversized result from the source. Limiting at the collection layer protects the output collection contract. The two places solve two different parts of the problem.

## 7. Pipelines Can Retain Data Before the Terminal Operation

Not every pipeline holds only one element at a time.

| Pipeline or collector | Data that may be retained |
| --- | --- |
| `map(...)` with no external storage | Values currently in flight and source buffers. |
| `toList()`, `collect(toList())` | Collected output elements. |
| `toSet()`, `distinct()` | State tracking distinct values. |
| `groupingBy(key)` with default list | All elements across all groups. |
| `groupingBy(key, counting())` | One count state per key. |
| `joining()` | Accumulated output string content. |
| `sorted()` on a source lacking the required order | May have to buffer data in order to sort. |

Reduction and grouping collectors are described in [Java Collectors](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html).

Example:

```java
List<ExportRow> firstRows = rows
    .sorted(Comparator.comparing(ExportRow::createdAt))
    .limit(100)
    .toList();
```

The final result has at most 100 rows, yet on a source not already ordered by timestamp, `sorted` may still have to process and buffer the entire dataset.

Flipping it to `limit(100).sorted(...)` changes the semantics: it only sorts the first 100 elements retrieved, rather than finding the top 100 elements by timestamp across the whole set.

When the requirement is top K in a given order, consider expressing sorting and limiting directly in a supported query. If processing in the application is unavoidable, a bounded top-K structure can be more suitable than sorting everything; preserve the exact comparator and tie-breaking rules.

Likewise, counting by a key that is nearly unique per row still grows the number of groups with N. Switching from a list to a map does not automatically create a memory bound.

## 8. Processing in Batches to Avoid Holding All Output

If the consumer can process incrementally, the application can collect up to B rows, hand off the batch, and drop references to that batch.

```text
Source
  -> batch 1: processed and released
  -> batch 2: processed and released
  -> ...
  -> final batch
```

The following method can be placed in `BoundedStreams`, with existing imports plus `java.util.function.Consumer`:

```java
public static <T> long forEachBatch(
    Stream<? extends T> source,
    int batchSize,
    Consumer<List<T>> sink
) {
    Objects.requireNonNull(source, "source");
    Objects.requireNonNull(sink, "sink");

    if (batchSize <= 0) {
        throw new IllegalArgumentException(
            "batchSize must be positive"
        );
    }

    Iterator<? extends T> iterator = source.iterator();
    List<T> batch = new ArrayList<>(
        Math.min(batchSize, 256)
    );
    long processed = 0;

    while (iterator.hasNext()) {
        batch.add(iterator.next());

        if (batch.size() == batchSize) {
            int delivered = batch.size();
            sink.accept(batch);
            processed += delivered;

            batch = new ArrayList<>(
                Math.min(batchSize, 256)
            );
        }
    }

    if (!batch.isEmpty()) {
        int delivered = batch.size();
        sink.accept(batch);
        processed += delivered;
    }

    return processed;
}
```

Contract of `sink` in the example:

- Runs synchronously and finishes processing the batch before returning.
- Does not mutate batch contents and does not retain references to the batch or rows in unbounded structures.
- On failure, propagates the error to the caller; does not pretend the batch succeeded.

The helper does not close the source. The service continues using `try-with-resources` and an appropriate transaction scope when calling it:

```java
// Body of a service method running inside a read transaction.
// sink has type Consumer<List<ExportRow>>.
try (Stream<ExportRow> rows = repository.streamRows(tenantId)) {
    long processed = BoundedStreams.forEachBatch(
        rows,
        500,
        sink
    );

    return processed;
}
```

With 1,201 rows and B = 500, the batches have sizes 500, 500, and 201. The helper never constructs a 1,201-row list.

This is an application-side buffer limit. It only keeps batch retention near `O(B × R)` if the source, sink, and other layers also keep bounded state.

The count is returned only when the method completes normally. If `sink` fails after producing partial side effects, retry and checkpointing policies remain domain responsibilities.

## 9. Ways Every Batch Can Accidentally Be Retained

Batching fails its purpose if the sink does this:

```java
List<List<ExportRow>> allBatches = new ArrayList<>();

// Each batch is retained inside a larger list.
BoundedStreams.forEachBatch(rows, 500, allBatches::add);
```

Total retained rows still grow with N.

An unbounded task queue produces the same outcome if the source reads faster than consumers process. For example, a producer generates 100 batches per second while consumers handle 20 batches per second; queued batches grow by about 80 per second as long as that load persists.

To keep bounds intact, specify limits at every stage:

| Stage | Bound needed |
| --- | --- |
| Batch being assembled | At most B rows or corresponding byte policy. |
| Queue between producer and consumer | Maximum batch count or capacity. |
| Active consumers | Maximum concurrent tasks. |
| File or response write buffer | Incremental flushing policy, without buffering the entire payload. |

With Q queued batches and W active consumers, the pipeline's working data can approach:

```text
(Active batch being built + Q queued batches + W batches being processed)
    × rows per batch
    × cost per row
```

This is an estimation model for independent batches, not an exact layout formula. Source data and overhead must be added.

A library writing data into a `ByteArrayOutputStream` and flushing only once at the end can still hold the entire export. Turning a huge list into a huge byte array does not eliminate the capacity issue.

## 10. Streamable, Wrappers, and the Persistence Context

### Wrappers Do Not Change the Underlying Data's Budget

`Streamable<T>` is a convenience abstraction over `Iterable`, providing stream creation and collection conversion. Its `toList()` API creates an unmodifiable list. See [Spring Data Streamable](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/util/Streamable.html).

If a `Streamable` or domain wrapper wraps an already-materialized collection, calling `stream()` does not reclaim the memory that collection has already allocated.

Scenarios to recognize:

```java
// If findAll already fetched the full result into a List,
// stream here only iterates over data already in memory.
List<AuditEvent> events = repositoryWithList.findAll();
Stream<AuditEvent> eventsStream = events.stream();
```

In the snippet above, `repositoryWithList` represents a repository with a `List`-returning `findAll()` method. This is not a change to the `AuditExportRepository` declared earlier.

Similarly, calling `toList()` inside a wrapper "for convenient reuse" can turn an iterable source into long-lived retained data. Explicitly decide whether the wrapper represents a source, a batch, or the full result.

### Managed Entities Can Be Retained Outside Application Collections

With Hibernate, the persistence context holds strong references to managed entities. See [Hibernate Session](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/Session.html).

Consequently, iterating entities in small batches can still cause memory to grow if the session retains entities from every batch read. `@Transactional(readOnly = true)` does not mean each entity is automatically detached after a consumer runs.

In an export needing only values, a DTO projection like the example avoids holding managed entities in the output. If entities are still needed, design the persistence context lifecycle, transactions, and detachment per use case; do not scatter `clear()` arbitrarily when pending writes exist.

These characteristics belong to JPA/Hibernate. Do not impose a persistence context or identical entity-release behavior onto every data store using Spring Data Commons.

## 11. Peak Memory Also Includes Copies and Concurrent Requests

A list may have capacity larger than its size. With `ArrayList`, capacity grows automatically and exact growth policy is not fixed across all implementations by the API. See [Java ArrayList](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ArrayList.html).

During resizing, data transformation, or serialization, peak memory can exceed steady-state result size. Do not treat output file byte size as exact heap byte usage.

Copying a collection usually copies references rather than deep-copying each DTO. Even so, new backing arrays or reference structures and intermediate buffers still require memory.

Concurrent load must also be factored in. If each task holds roughly 30 MiB and 12 tasks run concurrently, that portion alone is about 360 MiB before adding baseline heap.

Therefore, budgets must account for all of:

- Row count and per-result size.
- Number of concurrent tasks.
- How long results are retained before release.
- Buffers across transformation and output steps.

Increasing heap only changes available capacity. If the contract still permits unbounded result retention, a larger dataset can exceed the budget again.

## 12. Choose Structures Based on What the Caller Truly Needs

| What does the caller need? | Representation to consider |
| --- | --- |
| A single aggregate number | Aggregate query or reduction holding only required state. |
| A small, complete list | Query-side limit when supported, plus checking during collection. |
| One UI page | Return exactly one page or slice per module capabilities. |
| Full export of large datasets | Incremental reading and writing, bounded batches, without collecting all rows. |
| Ordered top K | Sort and limit at the source or an appropriate top-K algorithm. |
| Results re-iterated multiple times | Define storage location, capacity, and lifetime explicitly; may require off-heap/external storage. |

Do not collect every `Page`, `Slice`, or `Window` into one giant list and assume pagination has bounded total memory.

Spring Data Commons defines shared contracts; store modules determine exact querying and streaming support. Streams may hold store resources and must be closed within the proper lifecycle. See [Spring Data Commons: Streaming Query Results](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.query-streaming).

For very large results that must be re-read, consider designing an export persisted to a file or object storage and returning an export identifier. Even then, write incrementally and manage the lifetime of storage resources.

## 13. Practice Identifying What Holds Memory

Analyze the following variants without equating them merely because all mention `stream`:

1. Incremental source followed by `toList()`.
2. Incremental source, synchronous batch processing of 500 without retaining prior batches.
3. Batch size 500, adding each batch to a master list.
4. `groupingBy(action, counting())` with a handful of distinct action values.
5. Changing the grouping key to an almost-unique ID.
6. `sorted(...).limit(100).toList()` on a source not ordered by that comparator.
7. DTO list capped at 5,000 rows where one field can contain huge text.

For each variant, trace the reference retention path and identify which variable drives memory growth: total rows N, distinct keys D, batch size B, or per-element size R.

Test scenarios for verifying the helper's contract:

| Scenario | What to observe |
| --- | --- |
| Empty source | Empty collection; batching does not invoke sink. |
| Source with exact K rows | `collectAtMost` returns all K rows. |
| Source with K + 1 rows | Reports limit exceeded; does not return truncated output as a complete result. |
| 1,201 rows, batch 500 | Three invocations of sizes 500, 500, 201. |
| Sink fails on second batch | Source is still closed; no false completion result. |
| Multiple concurrent exports | Total budget accounts for all active runs. |

When evaluating capacity in a real environment, use test data with field lengths and key cardinalities close to production load. Measure peak memory, live retained objects, allocation rate, and GC behavior. Synthetic data reusing one short string for every row does not represent a dataset of varying long strings.

A verifiable memory policy must state bounds at the source, accumulator, queues, and output. Converting to a collection is a decision to retain data; make that decision with explicit capacity and result contracts.