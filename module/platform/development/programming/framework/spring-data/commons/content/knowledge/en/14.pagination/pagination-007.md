# Page.empty, Last Page, Out-of-Range Pages, and Data Changing Between Reads

A `Page` with empty content is not enough to conclude the entire query has no results. The dataset might truly be empty, the caller might have requested a page too far ahead, or data might have been deleted since the previous read. If every empty result is replaced with `Page.empty(...)`, the application can lose the known total count and mislead the UI about the current state.

This lesson belongs to the **Pagination** chapter of **SPRING_DATA_COMMONS**. Its goal is to read `Page` content and metadata accurately, use empty factories with the right semantics, distinguish the last page from out-of-range pages, and design clear behavior when data changes between reads.

## 1. Distinguishing Four States

| State | Page content | Possible total | Meaning |
| --- | --- | --- | --- |
| Result set has no matching entities | Empty | `0` | No data matches the filter under consideration |
| Last page with data | May equal size or be less than size | Positive | This is the final portion of the result set per metadata |
| Out-of-range page | Empty | Can still be positive | Data exists, just not at the position the caller requested |
| Query did not succeed | No successful result to interpret | Must not be set to `0` | Errors must be handled per the application contract |

Do not collapse these four states into the same "no data yet" message. They have different causes and different ways forward.

A negative page index or zero page size is a request structure issue, distinct from a non-negative index exceeding the end of the dataset. `PageRequest` does not need to know the total count to reject negative inputs; conversely, it does not know the total on its own to move far-ahead requests back to the last page.

## 2. Content and Metadata Must Be Read Together

Key members:

```java
page.getContent();
page.getNumberOfElements();
page.getSize();
page.getNumber();
page.getTotalElements();
page.getTotalPages();
page.hasContent();
page.isEmpty();
page.hasNext();
page.isLast();
```

| Information | Question answered |
| --- | --- |
| `getNumberOfElements()` | How many actual elements are on the current page? |
| `getSize()` | What is the requested page size? |
| `getNumber()` | What is the current page index? |
| `getTotalElements()` | How many total results does metadata report for the whole query? |
| `getTotalPages()` | How many total pages does the corresponding metadata report? |
| `hasContent()` / `isEmpty()` | Is the current slice's content empty? |
| `hasNext()` / `isLast()` | Per the current page contract, is there a next slice? |

`getNumberOfElements()` equaling `0` does not require `getTotalElements()` to also equal `0`.

Similarly, `isLast()` does not by itself confirm "this is the last page with valid data". An empty page at an out-of-bounds position can also have no next page and be reported as last per `PageImpl` metadata.

## 3. What Does Page.empty Create?

Commons provides two factories:

```java
Page<PurchaseOrder> noRequest = Page.empty();
Page<PurchaseOrder> withRequest = Page.empty(pageable);
```

They create an empty result without running a query and without counting data in the store.

### 3.1. Page.empty()

The no-argument form creates an empty page associated with an unpaged request. It does not preserve the page index, page size, or sort of a paged request the caller previously sent.

When building a response for a specific request, dropping request metadata can make it hard for the application to tell which page was requested.

### 3.2. Page.empty(pageable)

The form with `Pageable` preserves the corresponding request information while producing empty content with a total of `0`.

Example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable request = PageRequest.of(
        3,
        10,
        Sort.by(Sort.Order.desc("createdAt"), Sort.Order.desc("id")));

Page<PurchaseOrder> empty = Page.empty(request);
```

With the paged `PageImpl` in this example:

```text
Content              = empty
Page index           = 3
Requested size       = 10
Total elements       = 0
Total pages          = 0
```

This factory does not mean "only page 3 has no data, while the whole query might still have 23 entities". It expresses a total of zero.

Do not rely on a single rule on `getTotalPages()` to identify every form of empty result, especially when mixing unpaged and paged results. Read content, total, and request context; an unpaged form does not have the same index/size semantics as a paged request.

### 3.3. When Can the Empty Factory Be Used?

A reasonable case is when the application already knows for certain the logical query cannot have results. For example, the query is constrained by a complete set of candidate ids, and that set has no elements:

```java
if (candidateIds.isEmpty()) {
    return Page.empty(pageable);
}
```

This is only valid if business rules define an empty candidate set as "no matching candidates". If an empty filter means "do not apply filter", do not take that same branch.

Do not use `Page.empty()` to represent a connection error, an unexecuted query, or a total that the application does not yet know.

## 4. The Last Page Can Be Short or Full

Suppose the query has `23` entities and size equals `10`, with stable data:

| Page index | Offset | Content elements | Total elements | Total pages | `isLast()` per PageImpl |
| --- | --- | --- | --- | --- | --- |
| `0` | `0` | `10` | `23` | `3` | `false` |
| `1` | `10` | `10` | `23` | `3` | `false` |
| `2` | `20` | `3` | `23` | `3` | `true` |
| `3` | `30` | `0` | `23` | `3` | `true` |

Page index starts from `0`. The last page **with data** in the example is index `2`, whereas index `3` is already beyond the data range.

If the total equals `20`, the last page at index `1` has all `10` elements. Therefore:

```text
Content shorter than size can be an end-of-results signal in a simple query.
Content equal to size does not prove a next slice exists.
```

With `Page`, use metadata like `hasNext()` for the navigation contract instead of writing:

```java
boolean hasNext = page.getNumberOfElements() == page.getSize();
```

That expression is wrong when the total happens to be divisible by size.

## 5. An Out-of-Range Page Does Not Mean Total Equals Zero

Suppose the request has index `3`, size `10`, while the whole query has `23` entities. A result describing that situation can be constructed as:

```java
import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;

Page<PurchaseOrder> outside = new PageImpl<>(
        List.<PurchaseOrder>of(),
        request,
        23L);
```

This snippet illustrates known metadata and does not replace querying the store to determine the total.

Comparison:

| Value | `Page.empty(request)` | Empty page with total `23` |
| --- | --- | --- |
| Content | Empty | Empty |
| Page index | `3` | `3` |
| Size | `10` | `10` |
| Total elements | `0` | `23` |
| Total pages in paged example | `0` | `3` |
| Can we say the whole set has no results? | Factory is declaring total equals `0` | No |

Therefore, do not replace a repository result with an empty factory merely because its content is empty:

```java
Page<PurchaseOrder> result = repository.findByTenantIdAndStatus(
        tenantId, status, pageable);

// Loses the total count and existing result metadata.
if (result.isEmpty()) {
    return Page.empty(pageable);
}

return result;
```

Unless there is another business reason, return or transform the `Page` already received. To map entities to DTOs, use the container's `map(...)` to preserve metadata instead of building a new empty page.

## 6. isLast, isFirst, and hasPrevious Do Not Confirm a Page Has Data

For page index `3`, total pages `3` in the out-of-range example:

- Content is empty.
- `isLast()` can be true because there is no next page according to `PageImpl`'s calculation.
- `isFirst()` is false because index does not equal `0`.
- `hasPrevious()` can be true because there is still an index prior to the current index.

Navigation flags reflect positional relationships and metadata. They do not replace content checks or an application page-number validation policy.

In particular, if the caller requests index `100` in a set with only three pages, having a previous page does not mean index `99` will contain data.

### Do Not Call nextPageable Unconditionally

When there is no next page, `nextPageable()` can represent the absence of a next paged request with an unpaged value per the implementation's contract. Do not blindly use it as the next request and accidentally switch to an unpaged query.

Traversal loops must check the continuation flag:

```java
if (page.hasNext()) {
    Pageable next = page.nextPageable();
    // Use next if the application needs to fetch the next page.
}
```

Also distinguish `page.nextPageable()` from manually creating `pageable.next()`. A page request can construct the next index without knowing whether data remains.

## 7. Identifying Out-of-Range Pages from Known Metadata

In a paged result with a positive total and consistent metadata at the time of observation, valid indices with data lie within:

```text
0 to totalPages - 1
```

You can write a helper for application decisions:

```java
static boolean beyondKnownRange(Page<?> page) {
    Pageable request = page.getPageable();

    return request.isPaged()
            && page.getTotalElements() > 0
            && page.getNumber() >= page.getTotalPages();
}
```

The name "known range" emphasizes this is a conclusion based on currently available metadata, not a guarantee of a permanent snapshot.

### When Total Equals Zero

If the total is `0`, there is no page with data for computing `totalPages - 1`. Many applications choose to display the no-results state at the first position instead of computing a negative index.

If the initial request had an index greater than zero, the application may reset the display to the beginning per its chosen contract. However, never use `PageRequest.of(-1, size)` from a last-page calculation that failed to check the zero-total case.

Also do not use the `Page.empty(request)` factory as a way of discovering a real total. A zero total declared by that factory is only trustworthy when the application has a logical basis for constructing that result.

## 8. Choosing an Application Policy for Far-Ahead Requests

Commons does not dictate how the interface must react when a request exceeds the data range. You can pick one of these explicit contracts:

| Policy | Behavior | What to keep clear |
| --- | --- | --- |
| Return empty content at requested index | Preserve total metadata and current request | Caller understands this does not necessarily mean an empty entire set |
| Navigate back to a suitable page | Recompute or re-read the selected page | Response states actual position, avoiding pretending it is still the old index |
| Report out-of-range request per API contract | Do not return a normal data page | Distinguish from negative input, store errors, and no-results |

There is no single right choice for every product. A UI that just deleted the last item may want to step back to the previous page; an API that needs to preserve the exact request may return an empty page with total count.

### Creating a Request for the Last Known Page

Helper example, does not execute a query:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

static Pageable lastKnownPageRequest(Page<?> page) {
    Pageable current = page.getPageable();
    if (current.isUnpaged()) {
        return current;
    }

    int lastIndex = Math.max(0, page.getTotalPages() - 1);
    return PageRequest.of(
            lastIndex,
            current.getPageSize(),
            current.getSort());
}
```

Preserve the same filters and sort when re-reading with the new request. Do not keep only size and drop the sort tie-breaker or the original query's tenant/status predicates.

If data keeps changing, the newly calculated last-page request could still become out of bounds before running. A re-read policy should have an explicit bound, such as at most one adjustment per request, rather than looping indefinitely until data is found.

## 9. Repository Example and Deterministic Ordering

Suppose `PurchaseOrder` has `id`, `tenantId`, `status`, `createdAt`, where `id` is a unique identifier and `createdAt` is non-null. The main example uses **Spring Data JPA** with appropriately configured entity and infrastructure:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findByTenantIdAndStatus(
            String tenantId,
            OrderStatus status,
            Pageable pageable);
}
```

`OrderStatus` is a business enum, for example `NEW`, `PAID`, `CANCELLED`. Caller passes sort:

```java
Sort order = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));

Pageable request = PageRequest.of(2, 10, order);
```

The secondary key `id` gives entities sharing the same timestamp a clear relative order on unchanged data. It does not hold a snapshot across requests or between the content query and count query.

Sort names are mapped Java properties, not arbitrary SQL column names. Whether sort, paging, and count apply as expected still depends on the module and query type in use.

## 10. Deleting Data Can Make the Last Page Disappear

Suppose previously there were `23` entities, size `10`, and the last page was index `2` with three entities.

The caller deletes those three entities and re-reads index `2`. If only `20` entities now remain:

```text
Requested index      = 2
Offset               = 20
Content              = empty
Current total        = 20
Total pages          = 2
Last page with data  = index 1
```

This result does not prove the filter has no data; it reflects a position that has become out of bounds after deletion.

A UI can navigate back to index `1`, but must base that on the current state rather than merely decrementing the index assuming exactly one page was lost. If concurrent operations shrink the dataset sharply, stepping back one page may still not be enough.

If all matching data is deleted, total becomes `0`; at that point there is no "last page with data" to return to. Handle the empty-set state separately.

## 11. Inserts, Deletes, and Updates Can Shift Content

### 11.1. Inserting Before the Offset Causes Duplicate Elements

Suppose the data in the current ordering is:

```text
A, B, C, D, E, F
```

Page size equals `2`; the first page returns `A, B`. An entity `X` is inserted ahead of them:

```text
X, A, B, C, D, E, F
```

Page index `1` skips two positions and returns `B, C`. The caller sees `B` again.

### 11.2. Deleting Before the Offset Skips Elements

From the initial set, the caller reads `A, B`, and then `A` is deleted:

```text
B, C, D, E, F
```

Page index `1` at offset `2` returns `D, E`. Entity `C` can be skipped during that traversal.

### 11.3. Updating a Sort Key or Filter Moves Entities

An entity changing `createdAt`, ranking score, or status can shift positions or enter/leave the result set. An unchanged total count also does not prove content across pages stayed unchanged.

Therefore, separate three requirements:

| Requirement | Related mechanism |
| --- | --- |
| Disambiguating entities equal on primary sort | Complete set of sort keys |
| Resuming from a marker instead of offset | Keyset/scrolling if supported by module |
| Traversing the same dataset version | Snapshot, transaction, or fixed watermark suitable for the store |

Keyset can prevent some offset-induced shifts, but does not automatically create a snapshot when key values or filters change. `Page.empty` also does not solve any consistency problem in this table.

## 12. Content and Count Can Be Read at Different Moments

To return `Page`, the module may run a content query and a separate count. In some cases the framework can deduce the total without running count, so never assume there are always two queries.

When content and count are two separate reads, data can change between them. For example, content fetches some trailing entities, and then those entities are deleted before count runs; metadata may not reflect the exact same state as content.

`PageImpl` has a mechanism to adjust the total in certain situations where last-page content mismatches the supplied total. That reduces some formal inconsistencies, but does not:

- Re-run queries to verify data.
- Create a shared snapshot.
- Prove the count query has the exact right predicate.
- Fix a broken pagination design over joins or grouping.

Do not use the `PageImpl` constructor as a total-verification tool. If constructing pages manually, the application must provide substantiated metadata and understand the implementation's rules.

### Counting the Right Unit Also Matters

A join can generate multiple rows for the same root entity. Count must reflect the unit the UI displays. Wrong totals caused by non-equivalent queries must be fixed in the query/mapping, not dismissed as "data may change".

## 13. Preserving Information When Mapping or Filtering Results

To convert entities to DTOs, you can use:

```java
Page<OrderSummary> summaries = page.map(this::toSummary);
```

Assuming `toSummary` converts each element per contract. Mapping preserves the container's role and related metadata, even when content is empty while total remains positive due to a far-ahead request.

Conversely, filtering out page content in Java can make a page empty while the whole query still has data:

```text
Store returns 10 entities
    -> service drops all 10 due to an additional condition
    -> filtered content is empty
```

That does not make the original query's total become `0`. If the condition is part of the business filter being paginated, move it into the appropriate query mechanism. If intentionally post-filtering, the application contract must clarify which set the metadata is counting.

Projections also do not automatically fix counts or synthesize data when entities are missing. Auditing metadata does not automatically freeze data so later pages share the same version.

## 14. Distinguishing Out-of-Data-Range from Store Technical Limits

A request with a very large index can fall into different situations:

| Situation | How to interpret |
| --- | --- |
| Valid query, store can execute, offset lies past last result | Can receive an empty page with a known total |
| Offset exceeds representable range of provider/driver | May be rejected before or during execution |
| Backend has a deep-access limit | May throw an error per store API |
| Broken SQL, count query, or mapping | This is a query error, not a valid empty page |
| Connection or access permission failure | No basis to conclude total equals zero |

Do not catch every error and return `Page.empty(pageable)`. Doing so turns "unable to read data" into "read succeeded with zero entities".

Commons provides the `Page`/`Pageable` abstraction, while query behavior, offset limits, and consistency levels depend on the module, provider, driver, and store. Nor does a reactive repository automatically support `Mono<Page<T>>` just because Commons has `Page`; confirm supported result shapes per module.

If callers do not need the total, consider `Slice` or `Window` per store capabilities. However, changing the return type does not automatically solve concurrent update issues or out-of-range contracts.

## 15. Testing Important Boundaries

### 15.1. Zero Total and Totals Divisible by Size

With paged `PageImpl` of size `10`, stable data:

| Total count | Total pages | Index of last page with data | Element count of last page with data |
| --- | --- | --- | --- |
| `0` | `0` | None | None |
| `1` | `1` | `0` | `1` |
| `10` | `1` | `0` | `10` |
| `11` | `2` | `1` | `1` |
| `20` | `2` | `1` | `10` |
| `23` | `3` | `2` | `3` |

Cases `10` and `20` expose bugs that infer `hasNext` solely from content filling the page size.

### 15.2. Empty Factory and Out-of-Range Page

Illustrative contract check with JUnit, assuming `request` at index `3`, size `10`:

```java
Page<String> syntheticEmpty = Page.empty(request);
Page<String> outside = new PageImpl<>(List.<String>of(), request, 23L);

assertTrue(syntheticEmpty.isEmpty());
assertTrue(outside.isEmpty());

assertEquals(0L, syntheticEmpty.getTotalElements());
assertEquals(23L, outside.getTotalElements());
assertEquals(3, outside.getNumber());
assertEquals(3, outside.getTotalPages());
assertTrue(outside.isLast());
```

This check clarifies why empty content and the last flag are insufficient to conclude the whole set is empty.

### 15.3. Integration Checks with a Real Repository

Fixtures and operations should cover:

- No matching entities: empty first page and accurate total.
- Short last page and full last page: metadata remains accurate.
- Request past the last page: empty content while preserving positive total if query/count determines it.
- Entities sharing primary sort key: tie-breaker key disambiguates order accurately.
- Entities with wrong tenant/status: do not leak into content or count.
- Deleting trailing elements then re-reading old index: page adjustment policy works properly.
- Reading two pages with inserts/deletes in between: behavior matches declared consistency requirements.
- Query/store errors: not turned into a successful page with total zero.

If testing a concurrency scenario, explicitly control mutation timing and transaction boundaries. A static test fixture cannot prove the system maintains a snapshot across multiple requests.

## 16. Analysis Exercises

### Exercise 1: Two Empty Pages with Different Meanings

Request index `3`, size `10`. The first result is `Page.empty(request)`; the second result has empty content and total `23`.

**Analysis:** The first result declares a total of zero. The second says the dataset has three pages while the caller requested an index past them. Do not replace the latter with the former just to normalize empty content.

### Exercise 2: Full-Size Last Page

Total is `20`, page size `10`. The caller reads index `1` and receives ten entities.

**Analysis:** This is still the last page. Do not use `content.size() == pageSize` as proof of a following page.

### Exercise 3: Deleting All Content of the Last Page

Total drops from `23` to `20` after deleting the last three entities. The caller keeps index `2`.

**Analysis:** That index may return empty even though twenty entities remain in the set. The application may keep the empty response with metadata or redirect per policy, but must not conclude the entire filter has no results.

### Exercise 4: Why Does an Id Tie-Breaker Still Produce Duplicates?

Two pages use the same full sort, yet a new entity is inserted before the offset between the two reads.

**Analysis:** A sufficiently disambiguating key set does not prevent positional shifts. Continuation strategy and consistency level must be evaluated, not just sort structure.

### Exercise 5: Fallback on Connection Error

A service catches every repository exception and returns `Page.empty(pageable)` so the UI does not show an error.

**Analysis:** The service reported a successful zero-total result without evidence. Preserve or translate the error path per the application contract, keeping it separate from the no-data state.

## 17. Key Takeaways

- `Page.empty(pageable)` preserves the request while declaring empty content and total zero; it does not look up the total in the store.
- An empty page may be an out-of-range request while the result set still contains data.
- The last page can be full-size; `isLast()` also does not prove on its own that it is the last page with valid content.
- Policies for keeping an empty page, redirecting, or reporting out-of-range belong to the application contract and must preserve accurate metadata.
- Inserts, deletes, updates, and count queries running at different times can change page state; a full sort does not create a snapshot.
- DTO mapping, projections, store limits, and error handling must maintain the distinction between no data, wrong page, and inability to read data.
