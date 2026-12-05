# Avoiding findAll or Materializing Streams into Collections Unnecessarily

## 1. Limits Must Come from Use-Case Needs

In the **Performance** chapter of **SPRING_DATA_COMMONS**, a common mistake is fetching all data through a repository and only then filtering, sorting, or limiting in Java. A similar mistake occurs when a stream source is converted into a collection merely for convenience in the next processing step.

Repository, CRUD, pagination, and scrolling abstractions provide many ways to express requirements. However, return types like `Iterable`, `Stream`, or `Flux` do not by themselves prove that the query is bounded or that memory stays small.

Before choosing an API, ask:

- Do you need a single value, a single element, a page, or the entire dataset?
- Which predicates can be executed directly at the store?
- Is it truly necessary to hold all elements in memory at once?
- If the whole set must be traversed, can items be processed and released incrementally?
- Is the result limit part of the product contract or just an arbitrary truncation?

The goal is to read only the required amount of data and choose an appropriate consumption model, not to ban `findAll` or every `collect` operation in all situations.

## 2. Separate Four Independent Decisions

~~~text
Data scope:            Which records need to be read?
Result limit:          At most how many records are needed?
Data representation:   Which fields are needed?
Consumption style:     Hold everything or process incrementally?
~~~

A solution that changes only one decision may not be enough.

| Change | What It May Improve | What Is Not Yet Guaranteed |
| --- | --- | --- |
| `List` to `Stream` | Can process incrementally | Store stops returning all data |
| Entity to projection | Can reduce fields and object graph | Number of records is bounded |
| `findAll` to filtered query | Narrows the dataset | Matching set is small enough to fit in RAM |
| Adding query paging/limit | Bounds the result portion | Query avoids inspecting too much data at the store |
| Removing `collectList`/`toList` | Reduces retention in the consumer | Driver, ORM, or sink does not buffer |

To be effective, examine the entire path from query to final output.

## 3. Why Streaming After `findAll` Is Often Already Too Late

With `CrudRepository`, `findAll` returns `Iterable`. The following code creates a Java `Stream` from an `Iterable`:

~~~java
import java.util.List;
import java.util.stream.StreamSupport;

List<Invoice> selected = StreamSupport
        .stream(repository.findAll().spliterator(), false)
        .filter(invoice -> invoice.getStatus() == InvoiceStatus.PAID)
        .limit(50)
        .toList();
~~~

Java `Stream` evaluates its pipeline lazily in its own way, yet `findAll` has already been invoked to produce the source. If the module already loaded the entire result set when executing `findAll`, Java-side `filter` and `limit` do not go back to rewrite the store query.

Similarly, with an API returning a `List`:

~~~java
List<Invoice> selected = allInvoices.stream()
        .filter(invoice -> invoice.getStatus() == InvoiceStatus.PAID)
        .limit(50)
        .toList();
~~~

This pipeline may iterate over only part of the `List`, yet the entire `List` already exists. It does not undo the reading and materialization cost that already happened.

You should not infer that every `Iterable` eagerly preloads everything or that every `Iterable` is lazy. Actual behavior depends on the implementation. The crucial point is that **Java `limit` is not a store query-limit contract**.

### Filtering in Java Can Also Break Behavior

Suppose an API needs the 50 newest paid invoices. Fetching 50 arbitrary invoices and then filtering for `PAID` in Java may leave only a few items while missing paid invoices outside the initial 50 rows.

The correct operation order must be expressed at the query level:

~~~text
Filter the right set → Sort properly → Limit results.
~~~

Do not replace it with:

~~~text
Fetch an arbitrary set → Truncate → Filter and sort afterward.
~~~

## 4. Choose Repository Methods by the Question to Answer

| Need | Suitable Contract to Consider |
| --- | --- |
| Does matching data exist? | `existsBy...` |
| How many matching items exist? | `countBy...` or appropriate counting mechanism |
| Look up by ID | `findById` |
| Fetch a small, clearly bounded set | `First`/`Top` or a module-supported limited query |
| UI with page numbers and total count | `Page` |
| UI needing only to know if more remains | `Slice` |
| Sequential traversal by window | `Window` and scrolling if supported by the module |
| Streaming large datasets | `Stream`, reactive publisher, or suitable cursor |
| Summing or grouping data | Store-side aggregation where appropriate |

For example, there is no need to build a collection just to ask whether data exists:

~~~java
boolean hasPaidInvoices =
        repository.existsByTenantIdAndStatus(
                tenantId, InvoiceStatus.PAID);
~~~

This contract allows the implementation to execute an appropriate existence check. Do not assume every store generates the same query shape or has the same cost.

Similarly, `count` avoids materializing every entity in the application, though counting can still do substantial work at the store. When an exact total is not a requirement, do not add it just because an API is available.

### Do Not Silently Truncate Data

If the product needs all results, replacing `findAll` with `findFirst100` does not fulfill the requirement. Design pagination, scrolling, or export to retrieve all data.

If the product only needs the first 100 results, there must be a defined order and explicit documentation of that limit. "First 100 results" does not mean "all results."

## 5. Example Query with Filter, Sort, and Limit

Assume `Invoice` has properties `tenantId`, `status`, `createdAt`, `id`, `invoiceNumber`, and `total`. A projection serving the list:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public interface InvoiceRow {
    Long getId();
    String getInvoiceNumber();
    Instant getCreatedAt();
    BigDecimal getTotal();
}
~~~

Illustrative repository:

~~~java
import java.util.List;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.Repository;

public interface InvoiceRepository extends Repository<Invoice, Long> {

    boolean existsByTenantIdAndStatus(
            String tenantId,
            InvoiceStatus status);

    long countByTenantIdAndStatus(
            String tenantId,
            InvoiceStatus status);

    List<InvoiceRow> findFirst100ByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
            String tenantId,
            InvoiceStatus status);

    Slice<InvoiceRow> findByTenantIdAndStatus(
            String tenantId,
            InvoiceStatus status,
            Pageable pageable);
}
~~~

This is an illustrative declaration for a module supporting the corresponding query forms, not a guarantee that every store supports all keywords or return types.

The `First100` method expresses the bound directly in the repository contract. The projection expresses the fields to read. These two address different types of cost.

The sort includes `id` to break ties between invoices sharing the same `createdAt`. Do not rely on insertion order or arbitrary return order.

### Controlling Page Size

When accepting page size from a client, the service must validate the allowed range:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

if (requestedSize < 1 || requestedSize > 200) {
    throw new IllegalArgumentException(
            "Page size must be between 1 and 200");
}

if (pageNumber < 0) {
    throw new IllegalArgumentException("Page number must not be negative");
}

PageRequest request = PageRequest.of(
        pageNumber,
        requestedSize,
        Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")));

Slice<InvoiceRow> result =
        repository.findByTenantIdAndStatus(
                tenantId, InvoiceStatus.PAID, request);
~~~

The 200 limit is an illustrative application choice, not a Spring Data default.

Do not let a call path accidentally turn into an unpaged query if the contract allows only bounded queries. At the same time, capping page size does not solve all deep-offset costs; evaluate scrolling when the use case fits.

## 6. When Converting Results into a Collection Makes Sense

A collection is useful when the algorithm genuinely needs the dataset in memory, or when the contract returns a small, already-bounded list.

Examples:

~~~text
A page of at most 50 rows → convert to a DTO List to return from an API.
A window of at most 500 rows → form a batch to send to another system.
A lookup table with a managed size bound → load as a snapshot.
~~~

Conditions required:

1. The bound is defined and enforced.
2. The size of each element is evaluated.
3. Related objects do not turn a small set into a huge object graph.
4. Downstream layers do not accumulate multiple batches into a global collection.

A method name or `List` type does not prove the dataset is small. Bounds must come from the query, real data constraints, or a controlled contract.

### A Bounded Collection Differs from Unbounded Full Data

~~~java
List<InvoiceDto> rows = slice.getContent().stream()
        .map(this::toDto)
        .toList();
~~~

If `slice` already has a validated size, this operation differs fundamentally from collecting an entire unbounded query.

However, `toDto` can still load relationships or produce large data. Inspect the DTO mapping step as well, not just the input element count.

## 7. `Stream.toList` Does Not Lose Data, but Can Lose Memory Benefits

`Stream` is a processing model, not a guarantee that data will never be retained.

~~~java
try (Stream<Invoice> invoices = repository.openInvoiceStream(tenantId)) {
    List<Invoice> all = invoices.toList();
    processAll(all);
}
~~~

`openInvoiceStream` is an illustrative application API name; how streaming queries are declared depends on the module.

Here, every element is still collected into a `List` before `processAll` begins. If the original goal was processing large data without holding everything, that benefit was lost at the terminal operation.

Similar operations to watch:

- `collect(toList())` or `collect(toSet())`.
- `toArray()`.
- `collect(toMap())` across the entire dataset.
- `groupingBy` with groups retaining all elements.
- Manually appending every element to an external `List`.

Not every `collect` holds all data. A count, small aggregation, or grouping with bounded state has different memory characteristics. Analyze the state retained rather than looking only at API names.

### Intermediate Operations Can Also Retain Large Amounts of Data

| Operation | Characteristic to Watch |
| --- | --- |
| `sorted` | Usually must buffer data before emitting sorted results |
| `distinct` | Must remember seen values; memory depends on distinct count |
| `groupingBy` with list | Can retain nearly all elements across groups |
| `groupingBy` with counting | Retains state proportional to group count, not necessarily element count |
| `map`/`filter` | Can process incrementally, though inner functions may still buffer or access data |
| `limit` | Can stop consumption early, without guaranteeing the store did not read/prefetch more |

A stream pipeline without `toList` can still consume substantial memory if it contains `sorted`, `distinct`, or a data-accumulating sink.

## 8. Consuming Streams Within a Valid Resource Scope

For modules supporting `Stream`-returning queries, know whether the stream holds a cursor, connection, or session. The stream should be closed per the module's contract, typically using try-with-resources.

Imperative service example:

~~~java
@Transactional(readOnly = true)
public void exportInvoices(
        String tenantId,
        Consumer<InvoiceRow> sink) {

    try (Stream<InvoiceRow> rows =
            repository.streamForExport(tenantId)) {
        rows.forEachOrdered(sink);
    }
}
~~~

`streamForExport` is a method that must be implemented or declared using the streaming query mechanism supported by the specific module. `Consumer` and `Stream` belong to `java.util.function` and `java.util.stream`; the transaction annotation requires the corresponding Spring transaction configuration.

The snippet expresses this intent:

- Open the data source.
- Consume within an appropriate scope.
- Close the stream whether processing succeeds or throws an exception.

Do not return a stream from a method and end the transaction scope before the caller consumes it if the stream relies on that transaction's resources.

A terminal operation does not replace closing the stream. That `toList` or `findFirst` finished does not automatically prove the cursor was closed.

### Long Transactions and Slow Sinks

If the sink writes over the network or processes slowly, the stream can hold resources for a long time. Wrapping an entire export in a single transaction is not the default choice for every system.

Evaluate:

- Connection or cursor hold duration.
- Timeouts.
- Required consistency level.
- Impact of client disconnection.
- Recovery capability after partial processing.

Do not arbitrarily call `parallel` on a stream tied to resources of a single session/transaction. Switching threads does not automatically make drivers or persistence contexts safe for concurrent access.

## 9. Special ORM Note: Not Collecting Can Still Retain Entities

With JPA, the persistence context can retain references to managed entities. Therefore, iterating over many entities with a `Stream` without adding them to a `List` can still cause memory to grow.

`readOnly` can influence how the provider optimizes, yet it is not a universal guarantee that every object is released immediately after each step.

Options to consider:

- Use projections or DTOs appropriate for read-only tasks.
- Process by window/chunk.
- Choose appropriate persistence context boundaries.
- Tune fetch and driver settings based on measurements.

If using `clear` or `detach`, understand the impact on modified entities, lazy relationships, and unsynchronized data. Do not drop `clear` into a loop as a memory fix while ignoring persistence semantics.

Projections must also be verified against the actual query. An implementation that loads full entities and constructs projections afterward behaves differently from a query that truly selects fewer fields.

## 10. Traversing Everything with Windows Without Accumulating Everything

If the requirement genuinely is exporting every matching invoice, it can be split into windows. With a module supporting scrolling:

~~~java
Window<InvoiceRow>
findFirst500ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
        String tenantId,
        InvoiceStatus status,
        ScrollPosition position);
~~~

The projection in the example already includes `createdAt` and `id`, which are the keys used for sorting. Keyset also requires suitable key values and module support, including null handling.

Illustrative orchestration loop:

~~~java
public void exportByWindow(
        String tenantId,
        InvoiceStatus status,
        ExportSink sink) {

    ScrollPosition position = ScrollPosition.keyset();

    while (true) {
        Window<InvoiceRow> window = repository
                .findFirst500ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                        tenantId, status, position);

        if (window.isEmpty()) {
            if (window.hasNext()) {
                throw new IllegalStateException(
                        "Window is empty yet still reports having a next part");
            }
            return;
        }

        for (InvoiceRow row : window.getContent()) {
            sink.write(row);
        }

        if (!window.hasNext()) {
            return;
        }

        position = window.positionAt(window.size() - 1);
    }
}
~~~

`ExportSink` is an application abstraction and needs a contract covering write completion, buffering, and error handling. It is not a Spring Data Commons API.

The loop does not append windows into a global `List`. Transaction boundaries for each fetch or for the entire traversal session must be designed around the store and consistency requirements.

### Output Must Also Be Processed Incrementally

The following design still holds the entire output:

~~~text
Fetch each window
  → append every row into a StringBuilder or global List
    → finally write out to the client.
~~~

If the goal is bounded memory, the sink must also have a bounded buffer or stream incrementally in an appropriate format.

A 500-element window does not guarantee low total memory when the sink accumulates millions of rows.

### Checkpoints and Retries

If the task runs long, progress can be saved after the sink confirms a portion of data has been processed per contract.

Handle the gap between "output written" and "checkpoint saved." Items may be reprocessed on retry; the sink may need idempotency.

Do not assume a cursor is a fixed snapshot. Inserts, deletes, or sort-key updates between calls can affect results. If a consistent snapshot export is needed, design a mechanism supported by the store.

## 11. Reactive: `collectList` Differs from Controlled Consumption

A `Flux` source does not automatically guarantee results will not be collected together:

~~~java
return repository.findAll()
        .filter(this::matches)
        .collectList();
~~~

Here:

- Filtering runs in the application, not automatically pushed down into the query.
- `collectList` holds all results that pass the filter.
- The source query may still be unbounded.

If the repository and module support it, express filters, sorting, and limits via an appropriate query.

### `take` and `limitRate` Solve Different Problems

- `take` can cap how many elements the consumer receives and cancel the rest.
- That does not guarantee the store did not inspect a lot of data or the driver did not prefetch.
- `limitRate` regulates request pacing in the pipeline, not the total business element count.

When you need at most 100 results, control the limit in the query contract if the module permits, rather than merely appending `take(100)` after an unbounded `findAll` and assuming all cost has been eliminated.

### Pipeline Consumption

~~~java
return repository.findRowsForExport(tenantId)
        .concatMap(row -> sink.write(row))
        .then();
~~~

This snippet assumes `findRowsForExport` returns a `Flux` and `sink.write` returns a `Mono` representing write completion. Both are application contracts to implement per module.

`concatMap` preserves sequential processing, though prefetch and buffering across the entire pipeline must still be evaluated. If concurrent processing is used, bound concurrency and determine whether reordering is acceptable.

`collectList` remains appropriate when the input already has a small enough bound and the API genuinely needs a `List`. The problem is an unbounded or oversized dataset, not the operator name itself.

## 12. Estimating Memory by Retained State

A simple model:

~~~text
Retain everything:
M_peak ≈ N × W + buffers + mapping state + output.

Process by chunk:
M_peak ≈ K × W + buffers + retained mapping state + output.
~~~

Where:

- `N` is the total number of elements.
- `K` is the size of the chunk/window currently retained.
- `W` is the average memory of one element in the representation under consideration.

`W` does not equal database bytes or JSON bytes by default. Object graphs, strings, and Java metadata have their own overhead.

Example assuming `W` equals 2 KiB:

~~~text
1,000,000 elements × 2 KiB ≈ 1.91 GiB.
500 elements × 2 KiB ≈ 0.98 MiB.
~~~

This is only the data retained in the model, before adding driver, ORM, sink, and intermediate objects.

If the persistence context or sink still retains `N` elements, switching the loop to windows does not reduce total memory to `K × W`.

### Concurrent Requests

Bounds must also be evaluated under concurrency. One request holding an acceptable amount of data can still create heavy pressure when dozens of requests do so simultaneously.

Choose page size, window size, and concurrency based on aggregate load and latency, not a single isolated run.

## 13. Cases Where `findAll` Can Be Appropriate

`findAll` can be a reasonable choice when the dataset is genuinely small, controlled, and needed in full.

Examples:

- A lookup/code table with operational size bounds.
- Configuration data loaded as a bounded snapshot.
- Isolated test fixtures.
- Internal tools with a well-defined data scope.

Distinguish "currently small data" from "a contract guaranteeing this set is bounded." Business data that grows over time should not be treated as a lookup table merely because development currently has a few dozen rows.

If loading everything to cache, also evaluate snapshot size, refresh cadence, and holding both old and new copies simultaneously during refresh.

## 14. How to Verify a Change Is Effective

A useful measurement must run until data is actually consumed, not merely when the repository returns a lazy object.

Observe:

| Metric | Question |
| --- | --- |
| Returned element count | Does it match the bound and business criteria? |
| Actual query or command | Are filter, sort, and limit executed at the store? |
| Data engine must process | Is there an excessive scan or offset? |
| Transfer volume | Are unnecessary large fields loaded? |
| Allocation and heap over time | Does memory grow with N or stay flat per chunk? |
| Held resources | How long do cursors, connections, and transactions remain open? |
| Sink buffer | Is output accumulating everything in memory? |
| Export completeness | Are any items missing, duplicated, or cut off early? |

A test that only asserts 50 elements were returned does not prove the store inspected only 50 rows. Conversely, the store inspecting many rows does not automatically mean application heap must grow with the rows inspected.

### Test Data Must Be Sufficient to Expose Issues

You can use:

- Many records that do not match predicates.
- Records with large fields.
- Relationships with many elements.
- Results spanning multiple windows.
- Duplicate sort values and nulls according to policy.
- Slow sinks or failures mid-stream.

A mock repository cannot measure real data loading, cursors, or driver buffers. It can test orchestration logic, while conclusions about queries and memory require appropriate integration evidence.

## 15. Mistakes to Look For During Code Review

| Code or Design Pattern | Issue to Check | Direction to Fix |
| --- | --- | --- |
| `findAll` then `filter` | Loads out-of-scope data | Push predicates into the query |
| `findAll` then `sorted`/`limit` | Sorts and limits in Java after loading | Sort/limit at the store if appropriate |
| `stream` then `toList` to process row by row | Holds everything even though algorithm does not need it | Consume incrementally within resource scope |
| `groupingBy` retaining all elements | Data remains inside the groups | Store aggregation or smaller summary state |
| `findAll` to call `isEmpty` | Materializes data just to check existence | `existsBy` or an appropriate existence query |
| `findAll` to call `size` | Loads entities just to count | `countBy` when a total is needed |
| `window` then `addAll` into a global `List` | Bounds query but not memory | Process and release each window |
| `Flux` then unbounded `collectList` | Collects all results | Bounded query or incremental consumption |
| Long-lived entity `Stream` | ORM may retain entities; connection held long | Projection/chunks and appropriate boundaries |
| Building entire export string in RAM | Sink breaks incremental processing goal | Output with bounded buffering |

Do not swap APIs en masse merely for matching a pattern. First identify requirements, bounds, and retained state in each execution path.

## 16. Applied Exercise

1. Pick a `findAll` followed by `filter`/`limit` and describe the dataset actually required.
2. Rewrite the repository contract to express filtering, sorting, and limits.
3. Distinguish cases needing `Page`, `Slice`, and full traversal.
4. Locate a terminal operation or external collection retaining an entire stream.
5. Convert an export task to window-based processing or a resource-closed stream.
6. Inspect memory in both the ORM and sink, not just `List` objects in the service.
7. Simulate a mid-run failure and identify which data portion could be reprocessed.
8. Measure correctness, memory, and resource hold duration with sufficiently large data.

An effective read design bounds what need not be read and avoids retaining what need not be retained. When the full dataset is genuinely required, a controlled consumption pipeline from repository to final output is essential.
