# Dynamic Limit or First/Top Limits Within Supported Scope

In the **Scrolling** chapter of the **SPRING_DATA_COMMONS** module, result limits help break reading a large dataset into passes of controllable size. This lesson connects three abstractions: the repository query specifying what data to read, `ScrollPosition` specifying where to continue, and `Window<T>` holding the results of a single pass.

The practical goal is to pick a fixed limit with `First`/`Top`, pass a dynamic limit with `Limit`, and distinguish per-window size from the processing cap of the overall task. Query execution belongs to the Spring Data module for the specific data store; being able to declare a type in Java does not prove the store supports that query combination.

## 1. Identify where the limit applies

Suppose there are 135 paid orders, ordered by creation timestamp and identifier. An export task wants to read in batches of 50 orders, yet this run may process at most 120 orders.

There are two independent numbers:

| Concept | Value in example | Where decided |
| --- | --- | --- |
| Desired size of one window | 50 orders | `First50`, `Top50`, or `Limit.of(50)` |
| Cap for the entire run | 120 orders | Orchestration logic in the service |
| Actual number of elements received | Does not exceed the read pass limit | Query result |
| Position to continue reading | After the last read element | `Window` metadata |

With a supported scroll query, the fixed limit in the method name is reapplied when fetching the next window. Calling a `findFirst50By…` method repeatedly with continuation positions can traverse past 50 elements across the overall result set. This mechanism is presented in [Spring Data Commons Scrolling documentation](https://docs.spring.io/spring-data/commons/reference/repositories/scrolling.html).

In the scenario above, a sensible plan is to request 50, 50, and 20 orders in sequence. After the third pass, the task stops because 120 has been reached, even though matching orders remain in the data store.

## 2. Fixed limits with First and Top

`First` and `Top` are limiting keywords in the subject part of a derived query, before `By`. A number following the keyword expresses a fixed limit. The keyword list is a shared abstraction; each store has its own supported scope. See [Repository query keywords](https://docs.spring.io/spring-data/commons/reference/repositories/query-keywords-reference.html).

Assume `PurchaseOrder` is mapped in the application and has the properties:

| Property | Java type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique order id |
| `status` | `String` | Status, such as `PAID` |
| `createdAt` | `Instant` | Creation timestamp, non-null for all orders in the example |

A repository with a fixed window size can be declared as follows when the store module supports scroll queries:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

public interface FixedPurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    Window<PurchaseOrder> findFirst50ByStatusOrderByCreatedAtAscIdAsc(
            String status,
            ScrollPosition position);
}
```

Reading the method name part by part:

- `findFirst50`: requests at most 50 elements for the read pass.
- `ByStatus`: filters by the passed status.
- `OrderByCreatedAtAscIdAsc`: sorts by creation timestamp ascending, then order id ascending.
- `ScrollPosition`: provides the starting marker or continuation marker.
- `Window<PurchaseOrder>`: returns content together with navigation metadata.

`First50` can be replaced with `Top50` for the same limiting intent. If the number is omitted, `First` or `Top` defaults to limiting to one result; that is not how to declare a window of arbitrary size. Rules about default counts are described in [Limiting Query Results](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.limit-query-result).

Fixed limits fit a job with a stable configuration, such as always reading at most 50 orders per pass. If each request needs a different size, creating many methods differing only by `First20`, `First50`, `First100` makes the repository hard to scale.

## 3. Dynamic limits with Limit

`org.springframework.data.domain.Limit` has been available since Spring Data Commons 3.2. `Limit.of(n)` expresses a specific limit; `Limit.unlimited()` expresses imposing no limit through this abstraction. Do not use `null` to express an unlimited state. See [Limit API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Limit.html).

Declaration equivalent in windowed-reading goal, yet taking the size at call time:

```java
import org.springframework.data.domain.Limit;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    Window<PurchaseOrder> findByStatusOrderByCreatedAtAscIdAsc(
            String status,
            ScrollPosition position,
            Limit limit);
}
```

Example fetching the first pass:

```java
Window<PurchaseOrder> firstWindow =
        repository.findByStatusOrderByCreatedAtAscIdAsc(
                "PAID",
                ScrollPosition.offset(),
                Limit.of(50));
```

`Limit` is a query-control parameter, not a comparison condition against a property named `limit`. Do not add `AndLimit` to the method name to express window size.

In this lesson, the application chooses the convention `1 <= batchSize <= 500`. That is a service policy. The `Limit` abstraction itself does not impose one universal sign rule for every context; do not rely on it alone to validate window size for the application. When scrolling large datasets, intentionally pick a finite limit instead of passing `Limit.unlimited()`.

## 4. Combinations that must be declared explicitly

Pick only one source specifying the limit of a query method. Under Commons query method rules, do not combine `First`/`Top` with a `Limit` parameter; nor combine `Pageable` with `Limit`, because `Pageable` already carries page size. Similarly, `Pageable` already carries `Sort`. See [special parameters and invalid combinations](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html).

```java
// The following signatures illustrate invalid combinations.

// Invalid: two ways of declaring a limit in the same query method.
Window<PurchaseOrder> findFirst50ByStatus(
        String status, ScrollPosition position, Limit limit);

// Invalid: Pageable already has a page size.
List<PurchaseOrder> findByStatus(
        String status, Pageable pageable, Limit limit);

// Invalid: Pageable already contains sorting information.
List<PurchaseOrder> findByStatus(
        String status, Pageable pageable, Sort sort);
```

The signatures above are examples to avoid, not additions to the practice repository.

If both dynamic size and dynamic ordering are needed for a scroll query, a declaration form usable within supported store scope is:

```java
Window<PurchaseOrder> findByStatus(
        String status,
        ScrollPosition position,
        Sort sort,
        Limit limit);
```

In this form, the application must keep the `Sort` value fixed throughout the traversal pass. For instance, choose `createdAt ASC, id ASC` at the start and use that same ordering for subsequent calls. The complete code below uses `OrderBy` in the method name to keep the example compact and prevent changing order mid-pass.

Do not infer a general rule that every kind of limit automatically takes the minimum value. The rule combining `Top` with `Pageable` belongs to the pagination context; it does not make combining `Top` with `Limit` valid.

## 5. Reading and using Window metadata

`Window<T>` reports element count, empty state, whether a next window may exist, and the position of an element within the window. `positionAt(index)` takes an index within the current window; do not pass a page number or an index across the entire task. See [Window API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Window.html).

| Operation | Usage in loop |
| --- | --- |
| `window.isEmpty()` | Stop before computing the last element index |
| `window.size()` | Count elements actually received |
| `window.hasNext()` | Determine whether to request the next window |
| `window.positionAt(window.size() - 1)` | Obtain marker after last element of the processed window |

Do not rely solely on `window.size() == requested` to conclude more data follows. A window can exactly match the requested size yet still be the last window. Use the result's navigation metadata.

`ScrollPosition.offset()` is the starting position for offset scrolling, while `ScrollPosition.keyset()` is the starting position for keyset scrolling. These objects serve to start or continue a query, not as processing caps. See [ScrollPosition API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/ScrollPosition.html).

In scrolling, a continuation position is interpreted as excluding the element at that marker. Therefore, do not replace `ScrollPosition.offset()` with `ScrollPosition.offset(0)` to express the first pass: the second value already points to the element at offset 0, so the next read starts after that element. This rule is explained in [Scrolling using Offset](https://docs.spring.io/spring-data/commons/reference/repositories/scrolling.html#repositories.scrolling.offset).

## 6. Practice: reading window by window and capping the overall task

The service below uses `PurchaseOrderRepository` from section 3. `PurchaseOrder` and mapping configuration belong to the application using the store; the service depends only on shared abstractions.

```java
import java.util.Objects;
import java.util.function.Consumer;

import org.springframework.data.domain.Limit;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

public final class PurchaseOrderScroller {

    private final PurchaseOrderRepository repository;

    public PurchaseOrderScroller(PurchaseOrderRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public long consumeAtMost(
            String status,
            int batchSize,
            long maximumItems,
            Consumer<PurchaseOrder> consumer) {

        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(consumer, "consumer");

        if (batchSize < 1 || batchSize > 500) {
            throw new IllegalArgumentException(
                    "batchSize must be between 1 and 500");
        }
        if (maximumItems < 0) {
            throw new IllegalArgumentException(
                    "maximumItems must not be negative");
        }

        ScrollPosition position = ScrollPosition.offset();
        long consumed = 0;

        while (consumed < maximumItems) {
            long remaining = maximumItems - consumed;
            int requested = (int) Math.min((long) batchSize, remaining);

            Window<PurchaseOrder> window =
                    repository.findByStatusOrderByCreatedAtAscIdAsc(
                            status, position, Limit.of(requested));

            if (window.isEmpty()) {
                break;
            }

            for (PurchaseOrder order : window) {
                consumer.accept(order);
                consumed++;
            }

            if (consumed == maximumItems || !window.hasNext()) {
                break;
            }

            position = window.positionAt(window.size() - 1);
        }

        return consumed;
    }
}
```

Design choices in the example directly serve business requirements:

1. `maximumItems == 0` causes the loop not to execute, thus issuing no queries from this method.
2. `requested` is the smaller of batch size and remaining cap.
3. The service counts elements actually received, rather than adding the requested size.
4. It computes the last position only after confirming the window has elements.
5. The service finishes processing the current window before using the last position to read further.
6. No manual offset addition; continuation position is taken from returned metadata.

Assume there are exactly 135 matching orders and data does not change in the example; a call with `batchSize = 50` and `maximumItems = 120` progresses as:

| Pass | Processed before pass | Remaining cap | Limit sent down | Orders received | Total processed |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 120 | 50 | 50 | 50 |
| 2 | 50 | 70 | 50 | 50 | 100 |
| 3 | 100 | 20 | 20 | 20 | 120 |

After pass 3, `hasNext()` may still be `true` because 15 orders remain, yet the task has completed its cap. Stopping due to cap and stopping due to exhausting data are two different outcomes.

If the data source only has 73 orders, the service receives 50 and 23 in turn, then returns 73. If the source is empty, the service returns 0. These numbers are logical simulations of the example, not benchmark results or a test run.

### Read limit differs from processing limit

Another approach is always reading 50 orders and only processing 20 orders in the last pass. That preserves the processing cap yet brings extra data into the application. The example above deliberately shrinks `Limit` on the last pass to avoid fetching orders the task does not intend to use.

If processing part of a window and then saving a checkpoint, the checkpoint must correspond to the last element successfully processed. Saving the last position of the entire window in that case can skip unprocessed items upon continuation.

The illustrative service does not persist a durable checkpoint. If `consumer.accept` throws an error, the method stops and the error propagates to the caller. To use in a restartable workflow, the application must design progress recording and retry behavior per business requirements; the `Limit` number does not solve that.

### When to use WindowIterator?

When wanting to traverse all results in windows with a stable configuration, `WindowIterator` can track the current position and call the next-window fetcher on behalf of the application. See [WindowIterator API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/support/WindowIterator.html).

For the 50–50–20 problem, an explicit loop makes how the remaining cap is updated clear. If merely stopping an iterator after 120 elements while each pass always requests 50, the last pass may have fetched extra unused elements.

## 7. Sort, projection, and position type still must align

Reducing `Limit` only changes the read pass size. It does not replace the conditions for the query to continue accurately and efficiently.

With keyset scrolling, sort fields must be non-null and present in the result to extract the continuation position. Projections missing those fields can cause errors. Indexes aligned with the sort order help exploit keyset reading. Deep offsets still incur data-skipping cost even when the window is small. See [Scrolling using Keyset-Filtering](https://docs.spring.io/spring-data/commons/reference/repositories/scrolling.html#repositories.scrolling.keyset).

In the order example:

- Keep the filter `status = PAID` unchanged across passes.
- Keep the ordering `createdAt ASC, id ASC` unchanged.
- When practicing projections with keyset, return both `createdAt` and `id`.
- Only change the requested element count if adjusting read pass size is needed.

Data changing during traversal is a separate problem. For example, if the task changes status from `PAID` to another status as it reads, the matching set shrinks. With offset scrolling, continuing to skip the old element count on the shrunken set can skip orders. With keyset, updating fields participating in sorting also needs careful analysis. This is a consequence of how the application mutates the dataset, not a guarantee provided by `Limit`.

Therefore, in practice exercises start with fixed data and a read-only or export consumer. When moving to mutating processing, separately specify consistency requirements, transaction strategy, and failure recovery.

## 8. Understanding "within supported scope" accurately

Spring Data Commons provides the shared contract. The store module decides how to turn that contract into queries or operations against the data source.

Before applying the signatures in this lesson to a project, verify the following from documentation for the exact store version:

| Capability | What to confirm |
| --- | --- |
| Derived query with `First`/`Top` | Store supports the keyword and return type in use |
| `Limit` parameter | Commons version has this API and store module handles it |
| `Window<T>` result | Scroll API is supported for the specific query type |
| Position type | Offset, keyset, or another suitable form is supported |
| Projection | Returns enough data to construct continuation metadata |
| Query declaration mechanism | Derived queries, string queries, or fluent APIs may have different capabilities |

Concrete example: Spring Data JPA documentation states that the Scroll API can be used with query methods, Query by Example, and Querydsl, while noting that scrolling is not yet supported for string-based query methods and stored `@Procedure` query methods. Do not arbitrarily convert a derived query example returning `Window<T>` into `@Query` and assume capabilities stay the same. See [JPA — Scrolling Large Query Results](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html#jpa.query-methods.scroll).

If the store only supports a query returning `List<T>` with `Limit`, that result by itself does not carry scroll metadata. Pick a pagination/continuation API supported by the store, or build a repository fragment with an explicit continuation contract. Do not construct a `Window` yourself with `hasNext = true` just because the list happens to fill the size: you need evidence confirming more data actually exists.

## 9. Choosing an approach by need

| Need | Approach |
| --- | --- |
| Every read pass is always fixed at 50 orders | Derived scroll query using `First50` or `Top50` |
| Size varies across calls | Query method accepting `Limit`, if supported by the store |
| Run has a separate cap of 120 orders | Service tracks processed count and caps the last pass |
| Need to change order before starting a traversal pass | Use `Sort` within supported scope, then keep consistent |
| Only need a single group of results, no continuation | Limited query returning an appropriate type, such as `List<T>` |
| Want to traverse entire set in stable batches | Can use `WindowIterator` |

These choices solve different requirements of the same example. Clarify whether the requirement is "50 elements per pass" or "at most 50 elements for the entire task" before designing the repository.

## 10. Self-check practice exercise

Use a fixed dataset of 135 `PAID` orders, with `createdAt` and `id` suited to the chosen order:

1. Use the `First50` method to fetch the first window, then fetch the next window from the last order's `positionAt`.
2. Record the ids of read orders to observe the difference between a single-pass limit and total traversed orders.
3. Use the service with `batchSize = 50`, `maximumItems = 120`; explain why the last pass requests 20.
4. Change the cap to 0, then to 200; predict the number of processed orders in each case.
5. Replace the data source with an empty set and a set with exactly 50 orders; identify the roles of `isEmpty()` and `hasNext()`.
6. Explain why `Limit` is not added to a signature that already has `First50`, and why `offset(0)` does not substitute for the initial position.
7. For the store in use, identify the exact query types and scroll types supported before adapting the example to projections or custom-declared queries.

The target outcome is a repository clearly expressing how each pass is limited and a service clearly expressing the task's stopping condition. Continuation position metadata must remain tied to the exact filters, ordering, and data the traversal pass is using.
