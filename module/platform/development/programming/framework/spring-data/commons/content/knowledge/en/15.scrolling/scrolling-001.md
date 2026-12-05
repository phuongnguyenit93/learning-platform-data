# Window and ScrollPosition for Traversing Data in Chunks

In the **Scrolling** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), `Window<T>` and `ScrollPosition` provide a contract for sequentially reading chunks of a result set.

The application receives a Window, processes its content, obtains the continuation position, and then requests the next Window. This approach fits sequential traversal workloads where neither the total record count nor random jumps to arbitrary page numbers are required.

Commons defines the shared abstractions. Whether scroll queries can be executed, along with supported query types and offset/keyset strategies, still depends on the store module and version. The examples below assume the module in use supports the corresponding query method.

## 1. Three components of a scrolling pass

A traversal pass needs to specify:

| Component | Role |
| --- | --- |
| Filtering criteria and stable ordering | Defines the dataset and how elements are ordered. |
| Per-fetch limit | Controls the size of a single result chunk. |
| Starting or continuation position | Determines where to fetch the next Window. |

The two main abstractions:

- **Window** holds the fetched chunk of data and information on whether more chunks follow.
- **ScrollPosition** expresses the position within the result set to start or continue from.

You can picture it as:

```text
Starting point
  -> query -> First Window
  -> process -> position of last element
  -> query -> Second Window
  -> ...
  -> Last Window -> stop
```

Each Window fetch must still preserve the exact filters and ordering of the traversal pass. A position is only meaningful within the context of its corresponding query.

## 2. Window provides data and continuation capability

`Window<T>` lives in the `org.springframework.data.domain` package and has been available since Commons 3.1.

Commonly used APIs:

| API | Meaning |
| --- | --- |
| `getContent()` | Window content as a List. |
| `size()` | Number of elements in the current Window. |
| `isEmpty()` | Whether the Window is empty. |
| `hasNext()` | Whether there is a next Window. |
| `isLast()` | Whether this is the last Window. |
| `positionAt(index)` | Gets the position corresponding to the element at index in the Window. |
| `hasPosition(index)` | Checks whether the underlying mechanism provides a position at that index. |
| `map(converter)` | Creates a Window with converted content. |

Window extends `Streamable`, so it can be iterated with a for loop or appropriate operations over its content. It does not have a total element count or total page count contract like Page. See [Window API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Window.html).

The key point is that `size()` only describes the current chunk. A Window that reaches the maximum size can still be the last Window; do not replace `hasNext()` with a size-based guess.

## 3. ScrollPosition has its own starting points

`ScrollPosition` also belongs to `org.springframework.data.domain` and has been available since Commons 3.1.

Two common starting points:

```java
import org.springframework.data.domain.ScrollPosition;

ScrollPosition offsetStart = ScrollPosition.offset();
ScrollPosition keysetStart = ScrollPosition.keyset();
```

You can check:

```java
System.out.println(offsetStart.isInitial()); // true
System.out.println(keysetStart.isInitial()); // true
```

The factories for creating initial positions and continuation positions are described in [ScrollPosition API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/ScrollPosition.html).

### Continuation positions have exclusive semantics

For forward traversal in this chapter's examples, subsequent results start **after** the element pointed to by the position.

Suppose the first Window contains:

```text
Ticket 101, Ticket 102, Ticket 103
```

If you obtain the position of Ticket 103 and pass it back to the query, the next Window starts after Ticket 103. The application does not need to manually add one element to the received position.

### offset() differs from offset(0)

```java
ScrollPosition.offset();
```

expresses the starting point before selecting any specific element.

Meanwhile:

```java
ScrollPosition.offset(0);
```

expresses the position of the first element, at offset 0. Due to exclusive semantics, a query continuing after that position will skip the first element.

Therefore, to start from the beginning, use the no-argument factory instead of substituting the number 0.

For an initial `OffsetScrollPosition`, `getOffset()` also does not yet have a specific element offset to read and throws an exception according to the API contract. See [OffsetScrollPosition API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/OffsetScrollPosition.html).

## 4. Illustrative repository with explicit ordering

Assume `Ticket` is mapped according to the module and has:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique identifier. |
| `tenantId` | `String` | Tenant that owns the ticket. |
| `status` | `TicketStatus` | For example, OPEN or CLOSED. |
| `createdAt` | `Instant` | Creation timestamp. |

In the example, ID and creation timestamp are non-null.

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

The signature expresses:

- Filter by tenant and status.
- Sort by creation timestamp ascending, then ID ascending.
- Fetch at most three elements per Window.
- Accept a position to determine where this fetch starts.

In this scroll query, `First3` limits the size of each call. Traversing multiple Windows can process more than three tickets across the overall job.

ID acts as a tie-breaker when multiple tickets share the same timestamp. Having a total ordering helps keep chunk boundaries clear within a fixed result set.

Method names and domain mapping are only part of the setup. You need a module, version, and query type that support scrolling; Commons does not provide a storage engine for this interface on its own.

## 5. Fetch a Window and continue from the last element

First call:

```java
ScrollPosition position = ScrollPosition.offset();

Window<Ticket> window =
    repository.findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
        "ACME",
        TicketStatus.OPEN,
        position
    );
```

If there is data and a next chunk exists:

```java
if (!window.isEmpty() && window.hasNext()) {
    int lastIndex = window.size() - 1;

    ScrollPosition nextPosition = window.positionAt(lastIndex);

    Window<Ticket> next =
        repository.findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
            "ACME",
            TicketStatus.OPEN,
            nextPosition
        );
}
```

`lastIndex` is the index within the current Window, not a manually calculated global offset.

For example, if a Window has three elements, the last index is 2. Do not call `positionAt(window.size())`, as that position is out of bounds.

Also do not call `positionAt(window.size() - 1)` when the Window is empty: the calculated value is -1.

The mechanism of using the last element's position to request the next chunk is introduced in [Spring Data Commons — Scrolling](https://docs.spring.io/spring-data/commons/reference/repositories/scrolling.html).

## 6. A complete traversal loop

The service example below processes Windows sequentially without accumulating all results into a single List:

```java
import java.util.Objects;
import java.util.function.Consumer;

import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

public final class TicketTraversalService {

    private final TicketRepository repository;

    public TicketTraversalService(TicketRepository repository) {
        this.repository = repository;
    }

    public long visitOpenTickets(
        String tenantId,
        Consumer<Ticket> consumer
    ) {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(consumer, "consumer");

        ScrollPosition position = ScrollPosition.offset();
        long processed = 0;

        while (true) {
            Window<Ticket> window =
                repository.findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                    tenantId,
                    TicketStatus.OPEN,
                    position
                );

            if (window.isEmpty()) {
                break;
            }

            for (Ticket ticket : window) {
                consumer.accept(ticket);
                processed++;
            }

            if (!window.hasNext()) {
                break;
            }

            int lastIndex = window.size() - 1;

            if (!window.hasPosition(lastIndex)) {
                throw new IllegalStateException(
                    "Cannot resume from the last window element"
                );
            }

            position = window.positionAt(lastIndex);
        }

        return processed;
    }
}
```

Points to preserve:

1. The initial position is created using the initial factory.
2. Business conditions do not change between calls.
3. An empty Window is handled before obtaining a position.
4. The current content is processed before moving to the next chunk.
5. Use `hasNext()` to avoid an unnecessary follow-up query when the end is already known.
6. The new position is obtained from the Window, preserving the exact scroll mechanism provided by the query.

The example uses the general ScrollPosition type to pass along the position of a supported query. When a module or repository contract only accepts a concrete position type, you must declare and use the corresponding type.

Application-level business validation, transactions, and error handling need to be designed according to the module and use case; the traversal loop does not provide those policies on its own.

## 7. Illustration with a fixed dataset

Assume all timestamps are on the same day, in the same time zone:

| id | tenantId | status | createdAt |
| --- | --- | --- | --- |
| 101 | ACME | OPEN | 10:00 |
| 102 | ACME | OPEN | 10:01 |
| 103 | ACME | OPEN | 10:02 |
| 104 | ACME | OPEN | 10:03 |
| 105 | ACME | OPEN | 10:04 |
| 106 | ACME | OPEN | 10:05 |
| 107 | OTHER | OPEN | 10:06 |
| 108 | ACME | CLOSED | 10:07 |

For tenant ACME, status OPEN, and a limit of three elements:

| Call | Requested position | Content | Has next chunk? |
| --- | --- | --- | --- |
| 1 | Initial offset. | 101, 102, 103. | Yes. |
| 2 | Position of 103 from the first Window. | 104, 105, 106. | No. |

The second Window has all three elements, yet it is already the last. Checking `size() == 3` is not sufficient to conclude there is a next chunk.

Tickets 107 and 108 do not participate because they do not match the filter. Advancing the position does not bypass the tenant or status filter.

With offset scrolling, the position of Ticket 103 in the matching set in this example is offset 2. This is the position of the received element; the next pass starts after it, at the element with offset 3.

If `ScrollPosition.offset(0)` is used right from the first call, Ticket 101 is skipped and the first chunk will be 102, 103, 104 in this fixed dataset.

## 8. Offset and keyset differ in how they determine the continuation point

| Aspect | Offset | Keyset |
| --- | --- | --- |
| Positioning info | Position by element count in the result set. | Key values used to define the boundary. |
| Starting factory | `ScrollPosition.offset()`. | `ScrollPosition.keyset()`. |
| Thing to watch out for | Deep offsets may cause the store to scan through many items. | Requires suitable sort keys to reconstruct the continuation condition. |
| Execution requirement | Module must support the corresponding scroll type. | Module must support the scroll type and be able to extract the keyset. |

With ordering `createdAt ASC, id ASC`, keyset can use the pair of timestamp and ID values at the boundary to request subsequent elements.

If the module and query support keyset, the same traversal loop pattern can start with:

```java
ScrollPosition position = ScrollPosition.keyset();
```

Afterwards, still obtain the continuation position from `window.positionAt(...)`. Do not convert a received keyset position into a self-calculated offset and reuse it within the same pass.

Important requirements for keyset according to the Commons guide:

- Properties used as sort keys need to be non-nullable.
- The query result must contain the necessary properties to extract the keyset.
- Projections need to include the relevant sort fields.
- Indexes aligned with the filter conditions and ordering give the store a chance to execute efficiently.

Do not assume that simply changing the factory makes every query optimize itself. You must verify module capabilities and execution plans appropriate for the store.

## 9. WindowIterator reduces loop-control boilerplate

When the application only wants to process elements one by one, `WindowIterator` tracks the current position and requests the next Window on behalf of the caller.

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
).startingAt(ScrollPosition.offset());

while (iterator.hasNext()) {
    Ticket ticket = iterator.next();
    process(ticket);
}
```

`process(...)` represents application processing. The callback is where the query is executed for each position.

WindowIterator implements Iterator and tracks ScrollPosition across multiple Windows. It has been available since Commons 3.1. See [WindowIterator API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/support/WindowIterator.html).

This utility reduces repetitive boundary-checking code. It does not automatically create a data snapshot, business retry, or a transaction spanning the entire job.

Creating the iterator also does not mean all data has been loaded. When the iterator needs the next chunk, the callback may continue accessing the repository and raise an error at that point.

## 10. How do Window, Page, Slice, and Stream differ in contract?

| Type | Notable information or usage |
| --- | --- |
| `Page<T>` | Content together with total count metadata under the pagination contract. |
| `Slice<T>` | A chunk of results and a signal indicating whether a next chunk exists, usually tied to Pageable. |
| `Window<T>` | A chunk of results that can provide element positions to continue scrolling. |
| `Stream<T>` | A pipeline for consuming a data source, which may be tied to resources that must be closed when supported by the module. |

Window is a chunk of data already returned according to the query contract. Do not assume by default that it is an open database cursor held across all fetches.

Similarly, `window.stream()` provides a way to process Window content using a Java Stream; it does not automatically load the remaining Windows.

You can map the received content:

```java
Window<Long> idWindow = window.map(Ticket::getId);
```

This is an application-side content transformation. It differs from asking the store to query a projection containing only IDs. If using a projection for keyset, it must still satisfy the requirement to extract the necessary keys.

When choosing a continuation cursor, base it on the ordering and index of the corresponding original Window. Do not filter or sort a copy yourself and use the new index to infer the position of the old Window.

## 11. Continuation position is not a snapshot or an exactly-once guarantee

Stable ordering and ScrollPosition do not freeze data between queries.

For example, during traversal, the following may happen:

- Tickets are added or deleted.
- Status changes cause a ticket to enter or leave the filter.
- Sort values are updated and move across the already-read boundary.

Offset and keyset are affected differently, so you should not assume either provides a consistent snapshot of the dataset as of the starting time.

If the use case needs to traverse a fixed set, you need to design additional cutoff criteria, snapshots, or transaction policies appropriate for the store.

### Preserving the context of a position

Do not use a position obtained for tenant ACME with another tenant's filter, or change the sort order mid-pass and expect it to retain the same meaning.

If persisting a checkpoint, you need to know which of the following that position belongs to:

```text
Which filter.
Which ordering.
Which scroll strategy.
Which contract version or position representation.
```

ScrollPosition is a Java abstraction; do not assume its `toString()` is a public, stable token format for storing or sending over an API.

### Failure after processing part of a Window

In the service example, if the consumer throws an error after several tickets, the entire Window has not been fully processed. The continuation position should not be updated as if every element in the Window succeeded.

When re-running from a previous checkpoint, already-processed elements may be encountered again. Depending on the use case, you need duplicate-handling policies, transactions, or per-unit-of-work checkpoints.

Window and ScrollPosition do not inherently provide exactly-once semantics for application tasks.

## 12. Keeping per-chunk cost low across the whole system

Limiting each Window helps control the number of elements received in a single call, but does not guarantee total memory or store cost stays small.

Example that negates the benefit on the application side:

```java
List<Ticket> all = new ArrayList<>();

// If you keep adding every Window's content to all,
// the application still ends up holding the entire traversed set.
```

On the store side, deep offsets may require scanning through many results. With keyset, indexes and boundary conditions need to match to yield practical benefits.

In JPA, you also need to consider the number of entities held by the persistence context if choosing a long transaction. Do not infer from the Window size that all layers automatically release processed data.

Window size is a trade-off between call count, data volume per call, and processing cost. The value three in this chapter makes boundaries easy to see; the actual size should be chosen based on the workload.

## 13. Common mistakes when implementing a traversal loop

| Mistake or assumption | How to handle |
| --- | --- |
| Using offset(0) to start from the first element. | Use the initial offset(). |
| Calling positionAt(size()). | Use a valid index; the last element is size() - 1. |
| Getting a position when the Window is empty. | Check for empty first. |
| Passing the initial position again on every call. | Keep and update the position obtained from the processed Window. |
| Manually adding one step after positionAt. | Preserve the exclusive semantics of the received position. |
| Guessing hasNext from Window size. | Use hasNext/isLast metadata. |
| Changing filter or sort mid-pass. | Keep a consistent context or start a new pass. |
| Only catching errors around WindowIterator creation. | Errors can also occur when the iterator calls the repository further. |
| Keyset result missing sort fields. | Check the projection and the module's key extraction capability. |

## 14. Practice tracing a traversal pass

With this chapter's dataset:

1. Start with `ScrollPosition.offset()`.
2. Receive a Window containing 101, 102, 103.
3. Determine the last index is 2.
4. Obtain the position with `positionAt(2)`.
5. Call the same query, same tenant and status, with the received position.
6. Receive 104, 105, 106.
7. Stop when the Window reports no next chunk.

Then try these scenarios to verify the contract:

- No matching tickets: do not obtain a position from an empty Window.
- Exactly three tickets: the Window is full yet may already be the last.
- Multiple tickets with duplicate createdAt: the ID criterion must keep ordering clear.
- Consumer fails mid-Window: the checkpoint must not be marked past unprocessed items.
- Using keyset with a projection: the required keys must be present in the result.
- Changing store or module version: re-verify query support and position behavior.

Each Window transition must be able to answer three questions: which chunk has finished processing, which position defines the continuation boundary, and which query context must be preserved.
