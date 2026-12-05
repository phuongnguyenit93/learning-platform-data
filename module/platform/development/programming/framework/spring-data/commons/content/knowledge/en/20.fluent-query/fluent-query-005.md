# page, slice, scroll, and stream by Supported Version

Fluent queries let you keep the same search criteria while choosing the right way to receive results: a page with a total element count, a slice that only checks whether more data exists, a window that resumes from a position, or a stream that must be closed after use.

This lesson belongs to the **Fluent query** chapter of **SPRING_DATA_COMMONS**. The focus is on using these shared abstractions through a repository while recognizing limits imposed by the Spring Data version and each storage module's capabilities.

You should not choose a result type merely because an API name looks familiar. Each option carries a different contract regarding total counts, navigation, ordering, query cost, and resource lifecycle.

After this lesson, you can:

- Distinguish `Page<T>`, `Slice<T>`, `Window<T>`, and `Stream<T>`.
- Use the corresponding terminal operations in a fluent query when supported by your version.
- Traverse a scroll at the right position, distinguishing offset from keyset.
- Consume and close a stream within a valid resource scope.
- Choose how to read results based on UI requirements or large-data processing needs.

## 1. Placing Fluent Queries in Repository Context

This lesson uses Query by Example as the criteria source. Assume `Customer` is a domain type validly mapped by the store, with these properties:

| Property | Java Type | Role |
|---|---|---|
| `id` | `Long` | Unique identifier key |
| `displayName` | `String` | Display name |
| `active` | `Boolean` | Status filter |
| `createdAt` | `Instant` | Non-null sort key in scroll examples |

The code snippets assume the class has getters/setters and a constructor that does not introduce unintended filter values.

~~~java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setActive(Boolean.TRUE);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnoreNullValues()
    .withIgnorePaths("id", "displayName", "createdAt");

Example<Customer> example = Example.of(probe, matcher);
~~~

This example selects active customers. For an application using Spring Data JPA, the repository can be:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
~~~

`Customer` must be a valid JPA entity. With another store, choose the corresponding repository and mapping; do not simply swap dependencies and assume all behavior stays the same.

The general call form is:

~~~java
repository.findBy(example, query -> /* configure then fetch results */);
~~~

For synchronous QBE APIs, the callback works with `FluentQuery.FetchableFluentQuery`. It describes how to retrieve results for that execution. Do not return the fluent query object itself out of the callback to store and execute later.

This lesson does not use reactive APIs. Java's `Stream<T>` does not share the same contract as `Flux<T>` and does not inherently provide Reactive Streams backpressure.

## 2. Four Result Types Answer Four Different Questions

| Type | Primary Question | Includes Total Element Count? | How to Continue |
|---|---|---|---|
| `Page<T>` | Where does this page sit within the entire result set? | Yes | Next page's `Pageable` or page number |
| `Slice<T>` | Fetch a portion of results; is there a next portion? | Does not require total count | `nextPageable()` |
| `Window<T>` | Fetch a window starting from a continuation position | No | `ScrollPosition` obtained from an element in the window |
| `Stream<T>` | Consume results sequentially inside a processing scope | No | Iterate the stream until completion or early stop |

`Page` extends `Slice`, but assigning a `Page` to a `Slice`-typed variable does not eliminate a count query that was already executed.

`Window` is the result of scrolling, not a renamed page number. `Stream` is an object requiring lifecycle management, not a list that can be retained arbitrarily.

## 3. Checking Version Support at the Right Layer

There is no blanket conclusion like “Spring Data supports pagination, so every fluent query has `page`, `slice`, `scroll`, and `stream`”.

Three levels must be distinguished:

1. **Compile-time API:** Does `FetchableFluentQuery` in your dependency version have the method you want to call?
2. **Module implementation:** Does the store module implement that method and its corresponding optimizations?
3. **Runtime capability:** Do the query type, mapping, driver, and store support that read pattern?

APIs like `page(Pageable)` and `stream()` appeared in earlier fluent query releases; `scroll(ScrollPosition)`, `limit(int)`, and the `slice(Pageable)` terminal operation must be checked specifically in the version you use. The mere existence of `Slice` or `Window` in your dependencies does not prove that version's fluent query callback exposes the matching terminal operation.

Checklist when applying these operations:

| Intended Feature | Signature to Confirm in Fluent API | Additional Support to Confirm |
|---|---|---|
| Page | `page(Pageable)` | Data query and how total count is computed |
| Slice | `slice(Pageable)` | Whether implementation avoids count or delegates to page |
| Scroll | `scroll(ScrollPosition)` | Supported position kinds and how windows are built |
| Window limit | `limit(int)` | Whether implementation applies the limit in the store |
| Stream | `stream()` | Reading strategy, resources, and driver settings |

When checking versions, inspect the `Since` metadata of **the exact artifact in use**, then verify the module's capabilities in that same version line. Do not use Javadoc from a newer release line to assert that code will compile on an older line.

The `slice`, `scroll`, and `limit` examples in this lesson apply only when these conditions are met. If a method does not yet exist, choose a repository API supported by that version or upgrade Spring Data dependencies together. Avoid copying a new interface manually into an older project to “patch in” missing methods.

## 4. page: When Total Elements and Total Pages Are Needed

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

PageRequest request = PageRequest.of(
    0,
    20,
    Sort.by("createdAt").ascending()
        .and(Sort.by("id").ascending())
);

Page<Customer> page = repository.findBy(
    example,
    query -> query.page(request)
);
~~~

In this example:

- Page numbering starts at `0`.
- Page size is `20`.
- `createdAt` defines the primary order, and `id` distinguishes records with identical timestamps.
- The result provides both the page content and information about the entire result set.

~~~java
long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();
boolean hasNext = page.hasNext();
~~~

### 4.1. Cost of Total Element Count

To supply the total count, the implementation may need to run an additional count query. Some cases can infer the total from the returned content and skip the count. Therefore, do not assert that every `page` call always executes exactly two queries.

Still, if the UI must display “1,234 results, 62 pages”, the cost of computing the total is part of the requirement. Evaluate that cost against your actual filter criteria and indexes.

### 4.2. Deep Pages and Changing Data

Offset-based pagination may have to skip many records before returning a distant page. Simply reducing the page size does not fully solve deep-offset cost.

If records are inserted or deleted between two page fetches, record positions can shift. Ordering with a unique key makes order deterministic on a fixed dataset, but does not create a snapshot across multiple requests.

### 4.3. Placing Sort Explicitly in Pageable

When using `page` or `slice`, the examples place ordering directly inside `Pageable`. If you also call `sortBy(...)`, check the combination or precedence rules of your API version; do not assume two sort sources will be merged as you expect.

## 5. slice: When You Only Need to Know Whether More Results Exist

When supported by the version and module's terminal operation:

~~~java
import org.springframework.data.domain.Slice;

Slice<Customer> slice = repository.findBy(
    example,
    query -> query.slice(request)
);

boolean hasNext = slice.hasNext();
~~~

`Slice` provides content and navigation capability, without promising `getTotalElements()` or `getTotalPages()`.

It fits “Load more” buttons, lists with a “Next page” control, or UI flows that do not need to know the total record count.

### 5.1. Do Not Infer Optimization Solely from Return Type

A specialized implementation can read up to `pageSize + 1` records to determine `hasNext`, and then return at most `pageSize` elements.

That is a common strategy, not proof that every call returning `Slice` avoids counting. A default method or adapter may implement slice by delegating to page.

The following example still creates a page first:

~~~java
Slice<Customer> result = repository.findBy(
    example,
    query -> query.page(request)
);
~~~

The variable type `Slice<Customer>` does not alter how the query was executed. If the goal is avoiding a count, use the appropriate terminal operation and implementation, and confirm with actual query behavior.

### 5.2. Fetching the Next Slice

~~~java
if (slice.hasNext()) {
    Slice<Customer> next = repository.findBy(
        example,
        query -> query.slice(slice.nextPageable())
    );

    // Use next.getContent() for the next load.
}
~~~

This example assumes the initial `slice` is not reassigned within the lambda's scope. If writing a loop that updates the slice variable, store `Pageable` in an effectively final local variable before each callback.

A slice can still use offsets. Therefore, it removes the need for a total count, but does not inherently eliminate all limitations of deep offsets.

## 6. scroll: Reading by Windows and Continuation Positions

When supported by the API, `scroll` returns `Window<T>`. Each window contains a batch of results and lets you obtain the continuation position from a read element.

~~~java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Sort;
import org.springframework.data.domain.Window;

Sort order = Sort.by("createdAt").ascending()
    .and(Sort.by("id").ascending());

Window<Customer> window = repository.findBy(
    example,
    query -> query
        .sortBy(order)
        .limit(100)
        .scroll(ScrollPosition.offset())
);
~~~

Here `limit(100)` specifies the desired maximum size for one window in implementations supporting this usage. It is not a page number and does not cap the total number of elements across the entire traversal loop.

An implementation may read extra data to determine `hasNext`. Do not infer the exact number of rows read by the store from `window.size()` alone.

### 6.1. A Position Is a Continuation Point, Not a Page Number

The key characteristic of scrolling is **exclusive positioning**: the next fetch starts after the provided position.

To start before the first element with offset scrolling, use:

~~~java
ScrollPosition initial = ScrollPosition.offset();
~~~

Do not arbitrarily substitute:

~~~java
ScrollPosition afterOffsetZero = ScrollPosition.offset(0L);
~~~

These two values do not mean the same thing. `offset()` is the initial position; `offset(0L)` represents the position of the element at offset 0, so the next read starts after that position. Using the second as a starting point can skip the first element.

### 6.2. Getting the Position After the Last Processed Element

~~~java
if (!window.isEmpty() && window.hasNext()) {
    ScrollPosition nextPosition =
        window.positionAt(window.size() - 1);

    Window<Customer> next = repository.findBy(
        example,
        query -> query
            .sortBy(order)
            .limit(100)
            .scroll(nextPosition)
    );
}
~~~

`positionAt(...)` takes the index of an element in the window. Do not call `positionAt(window.size())`, as that index is out of bounds.

Do not manually add a batch size to a position when the API already provides positions from results. Manual arithmetic is prone to off-by-one errors and does not work for keysets.

## 7. Offset Scrolling and Keyset Scrolling

### 7.1. Offset Scrolling

Offset scrolling resumes based on the number of elements already traversed. It is simple to understand, but the store may still have to scan through preceding data before reaching the target position.

~~~java
ScrollPosition position = ScrollPosition.offset();
~~~

The advantage is a simple position model. The drawback is that cost can grow as you go deeper, and insertions or deletions before the current position can shift which elements appear on the next fetch.

A `Window` using offset does not automatically gain keyset performance characteristics just because the API is called scroll.

### 7.2. Keyset Scrolling

Keyset scrolling resumes based on the sort key values of the preceding element.

~~~java
Window<Customer> firstWindow = repository.findBy(
    example,
    query -> query
        .sortBy(order)
        .limit(100)
        .scroll(ScrollPosition.keyset())
);
~~~

With the order:

~~~text
createdAt ASC, id ASC
~~~

the forward continuation idea can be pictured as:

~~~text
createdAt > lastCreatedAt
OR
(createdAt = lastCreatedAt AND id > lastId)
~~~

This is a conceptual description for two ascending keys, not a guaranteed generated query. Descending sorts, mixed sorts, and how a store handles each data type require corresponding interpretations.

Keysets can help avoid skipping all rows preceding an offset when the store and indexes align. It is not a promise that every keyset query is fast regardless of filter predicates.

### 7.3. Conditions for Reliable Keyset Scrolling

Pay attention to:

- **Deterministic ordering:** Include a key that distinguishes records with equal primary sort values, such as `id` after `createdAt`.
- **Non-null sort values:** Keysets need to compare key values; nullable fields may not be supported or may not behave as expected.
- **Key availability:** Properties needed to construct the position must be present in the results as required by the implementation.
- **Appropriate indexes:** Evaluate both the filter criteria and the sequence of sort keys together.
- **Infrequently mutated keys:** If a sort key is modified during traversal, a record may move across the read boundary.
- **Store support for the position kind:** Having `scroll` does not mean every module supports both offset and keyset.

Some implementations append an identifier to the keyset order automatically. Even so, explicitly declaring the business order and tie-breaker key in code makes the contract easier to understand.

Do not use a nullable field such as `displayName` as a keyset key without an appropriate data policy and store support.

## 8. A Correct and Testable Scroll Loop

The following snippet illustrates reading active customers in batches. It assumes the version and store support `sortBy`, `limit`, and keyset scrolling.

~~~java
import java.util.function.Consumer;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Sort;
import org.springframework.data.domain.Window;

public void visitCustomers(
        Example<Customer> example,
        Consumer<Customer> consumer) {

    Sort order = Sort.by("createdAt").ascending()
        .and(Sort.by("id").ascending());

    ScrollPosition position = ScrollPosition.keyset();

    while (true) {
        // Lambda requires an effectively final local variable.
        ScrollPosition currentPosition = position;

        Window<Customer> window = repository.findBy(
            example,
            query -> query
                .sortBy(order)
                .limit(100)
                .scroll(currentPosition)
        );

        if (window.isEmpty()) {
            break;
        }

        for (Customer customer : window) {
            consumer.accept(customer);
        }

        if (!window.hasNext()) {
            break;
        }

        position = window.positionAt(window.size() - 1);
    }
}
~~~

There are four important decisions in this loop:

1. Every iteration uses the same filter and the same order.
2. Process the window before advancing the position.
3. Never read a position from an empty window.
4. Only update the position when a next iteration exists.

If every iteration reused `ScrollPosition.keyset()`, the query would restart from the beginning rather than continuing, potentially creating an infinite loop reading duplicate data.

If offset scrolling is needed, the starting point can be changed to `ScrollPosition.offset()` when supported by the implementation; subsequent iterations should still use the position obtained from the window.

### 8.1. Scroll Does Not Automatically Provide a Snapshot

Keeping the same sort order does not freeze the dataset. During traversal, records can be created, deleted, or updated.

For instance, if `createdAt` can actually be modified, a record could move ahead of or behind the read boundary. Offset scrolling is also affected when the count of preceding elements changes.

For jobs requiring a fixed dataset, design an explicit consistency policy: a cutoff timestamp, a fixed set of identifiers, a snapshot, or transactions suited to the store and job scale. A single timestamp cutoff does not solve every update case either; it must match how data is updated.

### 8.2. Checkpoints Must Align with Processing Outcomes

If using scroll for background processing and saving checkpoints:

- Save after successfully processing the corresponding chunk of data.
- On restart, reuse the same filter and the same order.
- Design idempotent or safe-to-repeat processing in case a failure occurs between processing and writing the checkpoint.

Scroll only provides a navigation mechanism. It does not guarantee “exactly-once processing per record” for external side effects.

### 8.3. Internal Positions Are Not Ready-Made Public Token Contracts

Do not treat `ScrollPosition.toString()` as a stable API token format.

If a UI needs to pass a continuation token across multiple requests, the application must define how to encode the position, direction, filter, sort order, and token version. When a user changes the filter or sort order, an old position may no longer be meaningful.

## 9. Projections and Sort Keys When Scrolling

A fluent query can choose a result type with `as(...)` if the module supports that projection.

Example of a projection containing all necessary fields:

~~~java
import java.time.Instant;

public interface CustomerRow {
    Long getId();
    String getDisplayName();
    Instant getCreatedAt();
}
~~~

~~~java
Window<CustomerRow> rows = repository.findBy(
    example,
    query -> query
        .sortBy(order)
        .limit(100)
        .as(CustomerRow.class)
        .scroll(ScrollPosition.keyset())
);
~~~

This example assumes the implementation supports combining an interface projection with keyset scrolling and can map the properties above.

If `createdAt` or `id` is omitted from the result, the module may be unable to construct a continuation position depending on the implementation. Therefore, optimizing projections must align with keyset construction requirements rather than keeping only fields visible in the UI.

A projection also does not prove that the store reads only the declared columns or fields. Check how the module maps and executes the query.

## 10. stream: Consuming Within a Valid Resource Scope

When the terminal operation is supported:

~~~java
import java.util.stream.Stream;

try (Stream<Customer> rows = repository.findBy(
        example,
        query -> query.sortBy(order).stream())) {

    rows.forEachOrdered(this::handleCustomer);
}
~~~

`Stream` may be backed by store resources such as an open cursor or query result. Therefore, using try-with-resources makes the responsibility to close the stream explicit, even if an exception occurs.

These examples assume `handleCustomer` is an application handler method. Do not retain a reference to the stream for use after the try block finishes.

### 10.1. Transactions Must Enclose Consumption When Required by the Store

In a JPA application where a stream query relies on persistence resources, the typical scoping pattern is:

~~~java
import java.util.function.Consumer;
import java.util.stream.Stream;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.Sort;
import org.springframework.transaction.annotation.Transactional;

@Transactional(readOnly = true)
public void processActiveCustomers(Consumer<Customer> sink) {
    Customer probe = new Customer();
    probe.setActive(Boolean.TRUE);

    Example<Customer> example = Example.of(
        probe,
        ExampleMatcher.matchingAll()
            .withIgnoreNullValues()
            .withIgnorePaths("id", "displayName", "createdAt")
    );

    Sort order = Sort.by("createdAt").ascending()
        .and(Sort.by("id").ascending());

    try (Stream<Customer> rows = repository.findBy(
            example,
            query -> query.sortBy(order).stream())) {

        rows.forEachOrdered(sink);
    }
}
~~~

This code resides inside a Spring bean and must be invoked through the application's transaction mechanism, usually via a Spring proxy. Simply adding the annotation and calling it internally on `this` does not always open a new transaction.

The transaction scope in this example covers both creating and consuming the stream. If a method merely returns the stream and ends the transaction, the caller may iterate after required resources have already closed.

Exact requirements vary by module. For stores other than JPA, determine how cursors are opened/closed and what read scope applies instead of copying every transaction setting blindly.

### 10.2. Returning a Stream Requires an Explicit Lifecycle Contract

A method returning `Stream<Customer>` can be a valid design if callers clearly understand:

- Who holds the required resource or transaction scope?
- Who consumes the data?
- Who closes the stream upon completion, early termination, or error?

If those answers are unclear, consuming inside the service is usually easier to control.

Do not return a stream as a JSON response expecting the framework to keep cursors, transactions, and error handling alive the way your application needs.

### 10.3. Stream Does Not Mean Constant Memory

A Java API returning a stream does not automatically guarantee that the store or driver delivers data in small chunks.

Actual behavior depends on:

- The driver and fetch size configuration.
- The module's implementation.
- How the store serves results.
- Whether entities are retained in a persistence context.
- Downstream operations applied to the stream.

For example:

~~~java
List<Customer> allRows = rows.collect(Collectors.toList());
~~~

collects the entire dataset back into application memory. Some operations such as `sorted()` on a Java `Stream` may also need to buffer many elements before emitting results.

If the goal is reducing memory footprint, choose the right adapter, projection, and consumption pattern. With managed entities in JPA, evaluate the persistence context as well; closing the stream does not turn the entire process into a stateless read.

### 10.4. Query-Level Limit Differs from Java Stream Limit

These two expressions do not share the same execution guarantees:

~~~java
query.limit(100).stream()
~~~

~~~java
query.stream().limit(100)
~~~

The first requests a limit on the fluent query when supported by the API and implementation. The second limits how many elements the Java `Stream` forwards downstream; it does not prove the underlying query carried a limit at the store.

Even when stopping early with `limit`, `findFirst`, or another short-circuiting operation, the stream still needs to be closed. A terminal operation does not replace the responsibility to call `close()` on a resource-backed stream.

### 10.5. Do Not Turn a Store Stream into Parallel Processing

Calling `parallel()` does not make a driver or persistence context thread-safe.

If parallel processing is needed, design clear boundaries separating data fetching and work execution—for example, reading independent batches of detached data and dispatching them to an appropriate executor. Do not share a single stream bound to a store session and managed entities across threads by default.

## 11. Choosing an Approach by Requirement

| Requirement | Typical Choice | What to Verify |
|---|---|---|
| Admin table showing total count and page count | `page` | Count cost, sort order, and deep offsets |
| “Load more” button, no total count needed | `slice` | Terminal operation exists in version; implementation avoids count if that is the goal |
| Multi-batch processing needing continuation from a position | `scroll` | Support for position kind, sort keys, checkpoints, and mutating data |
| Sequential reading inside one processing scope | `stream` | Cursor, transaction, resource closing, driver, and memory |
| Only a small bounded number of results needed | `limit` with suitable terminal operation | API and implementation support for store-level limiting |
| Asynchronous consumption with backpressure | Appropriate reactive API | Reactive module and corresponding read contract |

Commonly confused pairs:

- **Slice vs. keyset scroll:** Both avoid requiring a total count, yet a slice may still use offsets, whereas keyset uses key values to continue.
- **Scroll vs. stream:** Scroll returns positioned windows; stream supplies a consumption pipeline whose resource lifecycle must be managed.
- **Page vs. slice:** Page includes a total count; changing the variable type does not remove the cost of computing that total.
- **Stream vs. list:** A stream may be lazy and hold open resources; a list typically already holds all content in memory.

## 12. When a Version Does Not Yet Support a Terminal Operation

### 12.1. No slice in the Fluent Query Callback

You can pick another repository API supported by your version and module that returns `Slice`, provided it expresses the needed criteria accurately.

Using `page` and treating it as a `Slice` is only a typing choice. Do not treat it as a guarantee of skipping the count query.

If you manually design a query reading one extra element, you must handle limits, offsets, sorting, and `hasNext` properly. That is a custom query to maintain, not a simple type change.

### 12.2. No scroll or No Keyset Support

You can use pagination or batching through APIs supported by the module. However, accept and measure the characteristics of that read pattern, especially at deep offsets.

If keyset behavior is required, implement or use a query with key-based continuation predicates. Do not stuff a page number into a token and call it a keyset.

### 12.3. Stream Exists, but Implementation Does Not Stream Incrementally as Desired

If the driver or adapter still loads excessive data, consider:

- Configuring appropriate fetch behavior on the driver.
- Shrinking payload size through supported projections.
- Reading in bounded windows or batches.
- Switching query mechanisms if the current API does not provide the needed consumption pattern.

Do not conclude a solution is efficient merely because the return type is `Stream`.

## 13. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `slice(...)` fails to compile | Fluent API version lacks that method | Check artifacts and choose a compatible API |
| Method exists, but runtime throws unsupported error | Module or query kind has not implemented that capability | Verify store support and pick another mechanism |
| Using slice, yet count still runs | Implementation delegates to page or `page` is being called | Inspect terminal operation and actual queries |
| Scroll skips the first element | Passed `offset(0)` as the initial position | Use `ScrollPosition.offset()` to begin |
| Scroll repeatedly reads the first batch | Reinitialized position on every loop iteration | Extract position from the window just processed |
| Index error when retrieving position | Called `positionAt(size())` or used an empty window | Check emptiness and pass a valid index |
| Keyset fails to continue | Missing sort keys in result or null keys | Review data, projection, and module support |
| Results duplicate or skip across batches | Non-deterministic sort or mutating data | Add tie-breaker key and design consistency policy |
| Stream reports closed resource | Consumed outside required session/transaction scope | Enclose consumption in the proper scope |
| Using stream, yet memory usage remains high | Driver preloads too much, context retains entities, or full `collect` | Inspect the entire read path and consumption logic |
| Stopped reading early, yet resources remain held | Stream was never closed | Use try-with-resources |
| Export is slow despite small batches | Count, deep offset, missing indexes, or costly per-record processing | Measure query execution and processing separately |

## 14. Practice Exercise

### 14.1. Prepare Data with Clear Boundaries

Create 7 customers with unique `id` and non-null `createdAt`, of which 5 are active. Give at least two active customers the exact same `createdAt` to test the role of the `id` key.

Use the same `Example` selecting `active = true` and the same sort order:

~~~text
createdAt ASC, id ASC
~~~

Set each read size to `2`.

### 14.2. Verify page

- Read the first page and verify at most 2 elements.
- Verify the total element count is 5 on the fixed dataset.
- Verify the total page count is 3.
- Observe the data query and whether a count query is actually executed.

Do not write an expectation of “always two queries” if the implementation optimizes away the count in certain cases.

### 14.3. Verify slice When Supported

- Read slices sequentially with size 2.
- Expect content sizes of 2, 2, and 1 respectively.
- Expect `hasNext` to be `true`, `true`, and `false` respectively.
- Observe whether the implementation runs a count query.

### 14.4. Verify offset and keyset scroll

- For offset, start with `ScrollPosition.offset()`.
- For keyset, start with `ScrollPosition.keyset()`, if supported by the store.
- Continue using the position of the last element in the window just processed.
- On an unchanging dataset, verify all 5 identifiers are visited with no duplicates and no omissions.
- Run an intentionally incorrect case with `offset(0)` to observe the difference from the initial position.
- If using a projection, verify the requirements on keys needed to build positions.

### 14.5. Verify stream

- Consume all 5 results inside a try-with-resources block.
- Try stopping early after 2 elements and confirm resources are still closed.
- Trigger an error from the handler function to verify resource cleanup on failure.
- For a store requiring a transaction scope during reads, confirm that scope encloses consumption.

### 14.6. Record Your Environment's Capabilities

| Capability | API Version Has Method? | Module Executes It? | Observed Behavior |
|---|---|---|---|
| `page` | Yes/No | Yes/No | Content, total, count |
| `slice` | Yes/No | Yes/No | `hasNext`, count present or absent |
| Offset scroll | Yes/No | Yes/No | Initial position and next position |
| Keyset scroll | Yes/No | Yes/No | Sort keys and continuation query |
| `stream` | Yes/No | Yes/No | Read scope, resource cleanup, memory |

Making the right choice begins with the question your application needs answered: if you need a total count, use `page`; if you only need to know whether more items follow, consider `slice`; if you need batches with continuation positions, evaluate `scroll`; if you need sequential consumption within a resource scope, consider `stream`. Only then verify the version, implementation, and store to ensure actual read behavior meets requirements.
