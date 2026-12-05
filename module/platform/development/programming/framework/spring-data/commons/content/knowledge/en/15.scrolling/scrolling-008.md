# WindowIterator and Looping Across Multiple Windows

In the **Scrolling** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), a traversal pass typically repeats three steps: fetch a Window, consume its content, and then advance the position to fetch the next Window.

`WindowIterator<T>` encapsulates this control logic into an Iterator over individual T elements. The application provides a Window-fetching function; the utility tracks the current position and invokes the function when more data is needed.

This lesson focuses on the iterator's lifecycle, when repository access occurs, early stopping, and its limitations regarding error handling or checkpoints. The examples traverse forward and assume the store module supports the corresponding scroll query.

## 1. Iterator yields one element at a time, callback returns one Window at a time

Two contracts sit on opposite sides:

```text
Callback:
    ScrollPosition -> Window<T>

WindowIterator:
    hasNext() / next() -> receive one T at a time
```

Conceptual example:

```text
Callback call 1 -> [101, 102, 103]
Callback call 2 -> [104, 105, 106]
Callback call 3 -> [107]

Iterator gives caller:
101 -> 102 -> 103 -> 104 -> 105 -> 106 -> 107
```

`WindowIterator<T>` is not an `Iterator<Window<T>>`. The caller processes one ticket at a time, rather than receiving a Window from `next()`.

The class belongs to the `org.springframework.data.support` package, implements `Iterator<T>`, and has been available since Commons 3.1. See [WindowIterator API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/support/WindowIterator.html).

When a use case needs to know batch boundaries—such as recording a checkpoint after a Window—an explicit Window loop may still be a better fit.

## 2. Creating an iterator with a fetch function and initial position

Assume `Ticket` has the following Java properties:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique identifier. |
| `tenantId` | `String` | Tenant that owns the ticket. |
| `status` | `TicketStatus` | For example, OPEN or CLOSED. |
| `createdAt` | `Instant` | Creation timestamp. |

In the example, ID and createdAt are non-null, and domain mapping and store configuration are already set up.

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.CrudRepository;

public interface TicketRepository extends CrudRepository<Ticket, Long> {

    Window<Ticket> findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
        String tenantId,
        TicketStatus status,
        ScrollPosition position
    );
}
```

Creating the iterator:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.support.WindowIterator;

WindowIterator<Ticket> iterator = WindowIterator.of(
    position ->
        repository.findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
            "ACME",
            TicketStatus.OPEN,
            position
        )
).startingAt(ScrollPosition.keyset());
```

There are two steps:

1. `of(...)` accepts a Window-loading function and returns a builder.
2. `startingAt(...)` creates the iterator with the starting position.

In the example, the query must support keyset. If choosing offset for a supported query, use `ScrollPosition.offset()` as the initial position.

The builder and startingAt method are described in [WindowIteratorBuilder API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/support/WindowIterator.WindowIteratorBuilder.html).

Do not replace the offset starting point with `ScrollPosition.offset(0)`: that is the position of the first element, and exclusive continuation semantics will start after that element.

## 3. Callback must use the position passed in by the iterator

The most important part of the callback is forwarding `position` to the repository:

```java
position -> repository.findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
    tenantId,
    TicketStatus.OPEN,
    position
)
```

A broken callback:

```java
position -> repository.findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
    tenantId,
    TicketStatus.OPEN,
    ScrollPosition.keyset()
)
```

In the broken version, every load goes back to the starting point. If the first Window reports more data exists, the loop can repeatedly receive the same chunk of data.

The loader function must uphold the contract:

- Use the exact input position.
- Keep the same business conditions and ordering throughout a pass.
- Return a valid Window; when there are no results, use an empty Window per the source contract.
- Provide accurate `hasNext` metadata.
- Provide the position needed to continue when more chunks follow.

For an empty Window ending a pass, `hasNext` must reflect that no next chunk exists. Do not construct an empty Window yourself that still claims more chunks exist when there is no element to determine the continuation position.

Commons provides the traversal mechanism; the callback and module remain responsible for the correctness of each Window.

## 4. hasNext may execute a query

A call to `hasNext()` does not necessarily check only an in-memory variable. When no Window is held yet or the current Window has been exhausted, the iterator may invoke the callback to fetch data.

In the referenced Commons 4.1.0 implementation:

| Operation | Typical behavior |
| --- | --- |
| Create builder then call startingAt | Stores the loader function and position; does not load a Window yet. |
| First hasNext | May invoke the callback to load the first Window. |
| next while Window still has elements | Returns the next element of the currently held Window. |
| hasNext after Window is exhausted and has more | Obtains continuation position then loads a new Window. |
| hasNext after final Window is exhausted | Returns false, without loading an extra empty Window on its own. |

`next()` also checks whether elements remain, so it can trigger loading a Window if the caller has not called hasNext at that point.

While the currently held Window still has elements, multiple calls to hasNext do not cause the callback to be invoked again for every element. The control structure can be viewed in [WindowIterator source at Commons tag 4.1.0](https://github.com/spring-projects/spring-data-commons/blob/4.1.0/src/main/java/org/springframework/data/support/WindowIterator.java).

This has two practical consequences:

- Store access errors can occur during hasNext or next.
- Consuming the iterator is part of data-reading time; measuring only iterator creation time misses the main work.

## 5. Loop for processing all data

An illustrative service:

```java
import java.util.Objects;
import java.util.function.Consumer;

import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.support.WindowIterator;

public final class TicketVisitor {

    private final TicketRepository repository;

    public TicketVisitor(TicketRepository repository) {
        this.repository = repository;
    }

    public long visitOpenTickets(
        String tenantId,
        Consumer<Ticket> consumer
    ) {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(consumer, "consumer");

        WindowIterator<Ticket> iterator = WindowIterator.of(
            position ->
                repository.findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                    tenantId,
                    TicketStatus.OPEN,
                    position
                )
        ).startingAt(ScrollPosition.keyset());

        long processed = 0;

        while (iterator.hasNext()) {
            Ticket ticket = iterator.next();
            consumer.accept(ticket);
            processed++;
        }

        return processed;
    }
}
```

`processed` is the number of elements successfully processed by the consumer before the method returns normally. If an operation throws an error, the method does not return a count as if the work completed.

The number three in the method name is the per-load size, not the maximum total number of tickets the service is allowed to process. With seven matching tickets, the loop can process all seven across three Windows.

If no counter or custom control logic is needed, you can use:

```java
iterator.forEachRemaining(this::process);
```

`process(...)` is application processing. This is still a consumption process that can call the repository multiple times.

WindowIterator is an Iterator, not a collection that can be re-read at will. To start a new pass, you must create a new iterator with an appropriate position.

## 6. Early stopping and limiting the number of processed elements

Window limit differs from total work limit.

Suppose each Window has at most three tickets, yet this run may process at most four tickets:

```java
long processed = 0;
long maxItems = 4;

while (processed < maxItems && iterator.hasNext()) {
    Ticket ticket = iterator.next();
    process(ticket);
    processed++;
}
```

Placing the limit condition before hasNext avoids loading an extra Window once the work budget is reached right at a Window boundary.

If you write:

```java
while (iterator.hasNext() && processed < maxItems) {
    // ...
}
```

hasNext is evaluated first. Even after enough items have been processed, it may still load the next Window before discovering the limit condition is false.

### Stopping mid-Window does not undo what was loaded

With a processing limit of four elements and a three-element Window:

```text
Loaded:    [101, 102, 103]
Processed: 101, 102, 103

Loaded:    [104, 105, 106]
Processed: 104

Stop because four elements have been reached.
```

105 and 106 may have already been loaded into the Window yet not processed by the consumer. This is the difference between data fetched and business progress.

Similarly, maxItems equal to 0 should not invoke the callback at all if the budget is checked before hasNext and the iterator has not been consumed elsewhere.

## 7. Tracing boundaries on fixed data

Suppose there are seven matching tickets, ordered by createdAt ASC then ID ASC:

| id | createdAt |
| --- | --- |
| 101 | 10:00 |
| 102 | 10:01 |
| 103 | 10:02 |
| 104 | 10:02 |
| 105 | 10:03 |
| 106 | 10:04 |
| 107 | 10:05 |

All timestamps are on the same day, in the same time zone.

The callback needs to supply:

| Window | Content | hasNext |
| --- | --- | --- |
| 1 | 101, 102, 103. | true. |
| 2 | 104, 105, 106. | true. |
| 3 | 107. | false. |

Moving forward, the iterator takes the position of the last element of the consumed Window to request what follows. Thanks to the ID criterion, Ticket 104 sharing createdAt with 103 still falls after the corresponding boundary.

Expectations for callback invocation counts, with fixed data and accurate metadata:

| Consumption scope from a fresh iterator | Elements processed | Callback invoked |
| --- | --- | --- |
| No consumption, budget 0. | 0. | 0 times. |
| Stop after 3 elements, budget checked before hasNext. | 3. | 1 time. |
| Stop after 4 elements. | 4. | 2 times. |
| Consume all. | 7. | 3 times. |

These are callback counts, not an absolute guarantee of physical statement counts in every module. Providers, mappings, or related processing can generate extra work that must be observed separately.

## 8. In-memory example to observe the traversal loop

You can separate learning the iterator mechanism from database configuration using a small source via `Window.from(...)`.

Complete Java example:

```java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.data.domain.OffsetScrollPosition;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.support.WindowIterator;

public class WindowIteratorDemo {

    public static void main(String[] args) {
        List<Long> ids = Arrays.asList(
            101L, 102L, 103L, 104L, 105L, 106L, 107L
        );

        int windowSize = 3;
        AtomicInteger windowLoads = new AtomicInteger();

        WindowIterator<Long> iterator = WindowIterator.<Long>of(
            position -> {
                OffsetScrollPosition offset =
                    (OffsetScrollPosition) position;

                int start = offset.isInitial()
                    ? 0
                    : Math.toIntExact(offset.getOffset() + 1);

                int end = Math.min(
                    start + windowSize,
                    ids.size()
                );

                windowLoads.incrementAndGet();

                return Window.from(
                    ids.subList(start, end),
                    index -> ScrollPosition.offset(
                        (long) start + index
                    ),
                    end < ids.size()
                );
            }
        ).startingAt(ScrollPosition.offset());

        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }

        System.out.println(
            "windowLoads=" + windowLoads.get()
        );
    }
}
```

Expected output when running the example:

```text
101
102
103
104
105
106
107
windowLoads=3
```

How to read the simulated source:

- Initial position starts at index 0.
- A specific offset is a returned position, so the next pass starts at offset plus 1.
- The position function links the Window's local index to the offset in the source list.
- The `hasNext` argument `end < ids.size()` reflects whether elements remain after the current Window.

The `Window.from(items, positionFunction, hasNext)` overload and position contract are documented in [Window API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Window.html).

This source only illustrates loop control over seven IDs. It does not verify queries, mappings, indexes, or performance of a real store.

## 9. Window loading errors and element processing errors happen at different times

### Errors while fetching data

The callback can throw an error during hasNext or next when a new Window must be loaded.

Therefore, if there is an application error-translation boundary, its scope must cover consumption. Catching errors only around the line creating the iterator does not cover queries that occur later.

Do not turn a load failure into an empty Window to silently terminate if the contract requires reporting that the traversal pass failed.

### Errors after next has returned an element

Consider:

```java
Ticket ticket = iterator.next();
process(ticket);
```

If process throws an error, the iterator has already advanced past that Ticket from the current read position. Calling next again does not mean retrying the same Ticket.

The application must hold onto the element being processed if it wants to retry it, or restart from an intentionally designed checkpoint.

Do not assume catching and continuing guarantees every element succeeded.

### Iterator does not provide business retries on its own

WindowIterator does not decide:

- Which errors are retryable.
- Whether to retry one element or the entire Window.
- Where to record progress.
- How to handle side effects performed prior to the error.

Those decisions belong to the use case. If restarting from the beginning, account for the possibility of re-encountering already-processed tickets.

## 10. When checkpoints per Window are needed, use explicit boundaries

WindowIterator flattens Windows into an element stream. Its public API does not provide a business-progress getter or a built-in callback saying "this Window has been processed successfully".

If you need batch commits or saving positions after each Window, keep a Window loop:

```text
Fetch Window using saved position
  -> process Window content
  -> confirm unit of work succeeded
  -> obtain corresponding position to save checkpoint
  -> move to next Window
```

Moving forward, the end-of-Window position can be obtained via:

```java
ScrollPosition completedPosition =
    window.positionAt(window.size() - 1);
```

Check that the Window is non-empty and the mechanism supplies a corresponding position.

### Do not mark completion inside the load callback

The callback only proves data has been fetched. When the callback returns, the consumer may not have processed a single element of that Window yet.

If you save the Window's last position at load time as a success checkpoint, and then the process fails before finishing processing, a subsequent run may skip missing work.

Checkpoints and business side effects need an appropriate coordination policy. Holding a ScrollPosition alone does not create exactly-once semantics.

Positions must also be tied to the traversal pass's filter and ordering. Do not use `toString()` as a default public storage format without designing a proper representation.

## 11. Invariants to preserve when the callback accesses a repository

### Preserve filters and ordering

Within one iterator, do not change tenant, status, or ordering based on how many times the callback was invoked.

With keyset, the query must return the keys needed for extraction and use suitable sort properties that are non-nullable as required by the mechanism. With offset, deep positions can increase work at the store.

Requirements on sorts, limits, and positions are explained in [Spring Data Commons — Scrolling](https://docs.spring.io/spring-data/commons/reference/repositories/scrolling.html).

### Also consider consumers mutating the matching set

If traversing OPEN tickets with offset and the consumer transitions them to CLOSED, the matching dataset shrinks between queries. Old offsets can cause unprocessed tickets to be skipped.

Keyset determines boundaries differently yet also does not inherently create a snapshot. When the work itself changes filter conditions or sort keys, design a traversal approach suited to those changes.

### Keep a clear control flow

WindowIterator holds progress state. Do not share a single instance as a thread-safe source across multiple workers.

If parallel processing is needed, design independent data partitions and a separate coordination mechanism, rather than calling hasNext/next concurrently on the same iterator.

### Manage resources per module

WindowIterator does not implement AutoCloseable like Java Stream. Holding an instance does not mean an open database cursor spans the entire pass.

Transactions, persistence contexts, query resources, and lazy property access still must be managed per module. A long transaction holding many entities can grow memory even if each Window is small.

## 12. Choosing WindowIterator or a Window loop

| Need | Structure to consider |
| --- | --- |
| Sequential element-by-element processing, little concern for batch boundaries | WindowIterator. |
| Want to use while or forEachRemaining to consume all | WindowIterator. |
| Need to know precisely when each Window finished | Explicit Window loop. |
| Need per-batch transactions or checkpoints | Window loop and suitable progress policy. |
| Need to stop by processed count | Can use iterator with stop condition placed before hasNext. |
| Need total count or jumping to a page number | Revisit Page/Pageable contract rather than inferring from iterator. |

Whichever approach you choose, avoid accumulating every element into a large List if the goal is chunked processing.

Window size only limits what is fetched per call. Consumers, output buffers, and persistence layers must also maintain suitable memory policies.

## 13. Practice with the simulated source

Starting from the seven-ID example, vary only how it is consumed:

1. Call hasNext twice before the first next.
2. Consume exactly three elements then stop before calling hasNext again.
3. Consume four elements.
4. Consume all.
5. Change the list to exactly six IDs and consume all.
6. Use an empty list.

Expectations to verify:

| Scenario | What to observe |
| --- | --- |
| Two hasNext calls while first Window still has data | Does not reload the Window for every check. |
| Stop right at the three-element boundary | Does not load the next Window if no more data is requested. |
| Stop at the fourth element | Second Window has been loaded, yet not fully processed. |
| Seven IDs, size three | Three Windows loaded when traversing all. |
| Six IDs, size three | Two Windows; no third empty Window needed if metadata is accurate. |
| Empty source | hasNext is false; do not call next to get a dummy element. |

Then isolate failure scenarios in the callback and the consumer. Identify which elements were fetched, which succeeded processing, and which checkpoint is allowed to be used.

Tracing this way helps you use WindowIterator as an explicit data-traversal controller while keeping business progress and query correctness within the application's contract.
