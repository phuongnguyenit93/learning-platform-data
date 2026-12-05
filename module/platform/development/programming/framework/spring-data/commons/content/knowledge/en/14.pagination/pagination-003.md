# Page, Slice, and the Cost of Knowing Total Results

## 1. Not Every Interface Needs to Know the Total

A search screen may need to display "page 2 of 15", the total number of orders, and a button to jump to the last page. A feed only needs to return another batch of posts when the user clicks "Load more". Both interfaces fetch bounded data, yet they require different metadata.

Spring Data Commons provides `Page<T>` and `Slice<T>` to express that distinction:

- `Page<T>` provides page content along with total element count and total page count information.
- `Slice<T>` provides a slice of data along with navigation information, specifically whether a next slice exists, without requiring a total count.

Knowing the total is an additional data requirement. It may require a count query or equivalent work on the data store. If the caller does not use the total, choosing a return type that requires the total can create unnecessary work.

Conversely, dropping the total when the interface still needs it is not an optimization of the same functionality. First, identify the contract the caller actually needs.

Within the scope of Spring Data Commons, these are general abstractions. How pagination is applied, how counting works, and which return types are supported depend on the data store module. The JPA examples in this lesson have their scope explicitly noted and are not queries usable as-is for every repository type.

## 2. Page Extends Slice but Carries Additional Responsibility

In terms of type hierarchy, `Page<T>` extends `Slice<T>`. Therefore, a `Page` also provides the operations callers commonly use on `Slice`.

| Information or operation | Slice | Page |
| --- | --- | --- |
| `getContent()` | List of elements in the data slice | List of elements in the page |
| `getNumber()` | Page/slice number per pagination request | Yes |
| `getSize()` | Requested size | Yes |
| `getNumberOfElements()` | Actual number of elements in the current result | Yes |
| `hasNext()` | Whether there is a next slice | Yes |
| `hasPrevious()` | Information on whether there is a previous slice by pagination position | Yes |
| `getTotalElements()` | Not part of the contract | Total number of matching elements |
| `getTotalPages()` | Not part of the contract | Total number of pages based on total info |

Distinctions to keep clear:

- `getSize()` does not necessarily equal the actual number of elements received.
- `getNumberOfElements()` is not the total number of records matching the query.
- `getContent().size()` also reflects only the current content.
- `hasNext()` answers whether you can continue forward, not the total number of remaining pages.

For example, requesting size 20 when the last page only has 7 elements: size remains the requested size, while the actual number of elements is 7.

### 2.1. Changing the Variable Type Does Not Change How the Query Ran

If the repository returns `Page`, the following snippet does not eliminate the cost of computing the total:

```java
Slice<PurchaseOrder> result = repository.findPageByCustomerIdAndStatus(
        customerId, status, pageable);
```

The object is viewed through the `Slice` type, yet the query method still has a contract returning `Page`. Similarly, calling `page.getContent()` and ignoring total in the controller does not prove the count query was not executed.

To change the data retrieval strategy, choose a query method or implementation with the appropriate contract, rather than merely changing the variable type at the call site.

## 3. Pageable Specifies Which Slice of Data to Fetch

A pagination request is typically created as follows:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")));
```

In this model:

- Page numbers start at 0.
- Size 20 means requesting at most 20 content elements for one page or slice.
- Sort expresses the ordering to use when determining the data slice.

With standard offset pagination, the offset is computed from the page number and page size. For example, page 3 with size 20 has offset 60.

`Pageable` does not decide on its own whether the caller needs a total. The same `Pageable` request can be used for a query method returning `Page` or `Slice`, if supported by the module.

The ordering must be unambiguous enough for pagination. If multiple orders share the same `createdAt`, the secondary key `id` breaks ties among equal values. However, a deterministic ordering on unchanged data does not guarantee that data will not change between two requests.

## 4. How Does Page Obtain Total Information?

### 4.1. Data Query and Count Query

A common `Page` execution approach in relational repositories consists of:

```text
Data query: fetches the result slice at the requested offset and limit.
Count query: determines the total number of elements matching the same criteria.
```

Conceptual SQL example, without fixing syntax for every database engine:

```sql
-- Page content
select ...
from purchase_orders
where customer_id = :customerId
  and status = :status
order by created_at desc, id desc
-- apply offset and limit per database engine

-- Total number of matching elements
select count(*)
from purchase_orders
where customer_id = :customerId
  and status = :status
```

The count query does not just count the rows fetched in the current page. If 12,500 orders match and the page returns 20 orders, the total must reflect 12,500 according to the query contract and conditions, not 20.

Limiting the page content does not make the total calculation only consider those same 20 rows.

### 4.2. Not Every Page Always Runs Exactly Two Queries

Some execution paths can infer the total from the number of elements and page position in qualifying cases, such as when there is already evidence of the end of the result set. In such cases, a separate count query can be skipped.

The exact mechanism depends on the module, version, and query form. Therefore, neither of the following statements should be treated as an absolute rule:

- "Returning Page always executes exactly two SQL statements."
- "Returning Page does not need count because the current page already has data."

The contract requiring total information still holds. The framework can only skip a step if it has another basis to determine that information. Observe the actual execution path if query count or cost is what you are optimizing.

### 4.3. Total Is Part of the Result, Not a Free Measurement

With a small filter well supported by indexes, a count may be relatively cheap. With joins, complex predicates, large datasets, or aggregations, the counting work can be significant.

Do not conclude that every count scans the entire table or is always slower than the data query. Nor should you assume count is cheap merely because entities do not need to be loaded.

## 5. Slice Determines Remaining Data by Reading Ahead

A common `Slice` execution pattern is requesting at most `size + 1` elements from the current position. The extra element read is used to determine `hasNext`, and is then omitted from the returned content.

Example with size 3:

```text
Read at most 4 elements.
If 4 are received: return the first 3 elements and hasNext = true.
If 0 to 3 are received: return all received elements and hasNext = false.
```

This is a common execution pattern, not a guarantee that every module uses the exact same internal query. The key contract is that continuation metadata reflects an accurate retrieval strategy.

### 5.1. Illustration with 7 Elements

Suppose a clearly ordered result set consists of ids 101 through 107, with size 3:

| Slice | Offset | Data potentially read to decide | Returned content | hasNext |
| --- | --- | --- | --- | --- |
| 0 | 0 | 101, 102, 103, 104 | 101, 102, 103 | true |
| 1 | 3 | 104, 105, 106, 107 | 104, 105, 106 | true |
| 2 | 6 | 107 | 107 | false |

Slice 0 can tell there is at least one element following it, but does not know whether the entire result set has 7 or 70,000 elements.

An element used as evidence of more data may be read again when querying the next slice. That is intentional minor extra work to avoid requiring a total count.

### 5.2. Full Size Does Not Prove a Next Slice Exists

If the entire result set only has 6 elements, the second slice may return exactly 3 elements while `hasNext` is still false, because there is no fourth element to prove continuation.

Therefore, a method returning `List<T>` with size 3 cannot rely solely on `list.size() == 3` to conclude `hasNext = true`. An additional mechanism such as reading one extra element or another suitable check is needed.

### 5.3. Reading size + 1 Is Not the N+1 Query Problem

"Reading one extra row" here is different from the N+1 problem where each entity triggers another query to load associations. `Slice` can avoid the count query yet still suffer from N+1, lazy loading, or other additional queries caused by mapping and how data is accessed.

Do not promise that returning `Slice` always means exactly one data store access for the entire request.

## 6. Comparing Cost by Work Required

A simple model can be used for discussion, without treating it as a fixed timing formula:

```text
Page Cost
  = fetch content
  + determine total when needed
  + map and process related data

Slice Cost
  = fetch content and enough evidence of a next slice
  + map and process related data
```

Commonly influential factors:

| Factor | Impact to consider |
| --- | --- |
| Matching record count | Count may have to examine a much larger range than page content |
| Joins and deduplication | Total entities may differ from total intermediate rows |
| Filter criteria | Affects both the data query and count |
| Sort | Data query may do substantial work even when returning few rows |
| Deep offset | Slice using offset can still incur cost skipping preceding regions |
| Mapping and relationships | May trigger extra queries or load large amounts of data |
| Request frequency | A moderately cheap count run continuously still accumulates cost |

Choosing `Slice` can remove the total requirement from the call path. It does not fix indexes, eliminate unnecessary joins, or automatically turn offset into keyset.

If the number of queries drops while latency stays roughly the same, the expensive part may lie in the data query or entity processing. Measure the right component instead of looking only at the return type.

## 7. Illustrative Repository: Same Filters, Different Result Contracts

Suppose entity `PurchaseOrder` has properties `id` of type `Long`, `customerId` of type `Long`, `status` of type `String`, `createdAt` of type `Instant`, and `total` of type `BigDecimal`. The entity is properly mapped for the data store module.

A repository can expose three methods when the module supports the corresponding result types:

```java
import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findPageByCustomerIdAndStatus(
            Long customerId, String status, Pageable pageable);

    Slice<PurchaseOrder> findSliceByCustomerIdAndStatus(
            Long customerId, String status, Pageable pageable);

    List<PurchaseOrder> findListByCustomerIdAndStatus(
            Long customerId, String status, Pageable pageable);
}
```

`Page`, `Slice`, or `List` in the name segment before `By` helps readers distinguish the methods. The return type contract is what actually matters for choosing how the result is handled; putting the word `Slice` in a method name will not make a method returning `Page` skip the count.

Java does not allow overloading two methods solely by return type. Using distinct names in the example clearly compares the three contracts without creating duplicate signatures.

### 7.1. Service Choosing the Right Need

The following example service uses the same validation and `Pageable` creation:

```java
import java.util.Objects;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;

public final class OrderReadService {
    private final PurchaseOrderRepository repository;

    public OrderReadService(PurchaseOrderRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public Page<PurchaseOrder> searchWithTotal(
            Long customerId, String status, int page, int size) {
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(status, "status");
        return repository.findPageByCustomerIdAndStatus(
                customerId, status, request(page, size));
    }

    public Slice<PurchaseOrder> loadMore(
            Long customerId, String status, int page, int size) {
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(status, "status");
        return repository.findSliceByCustomerIdAndStatus(
                customerId, status, request(page, size));
    }

    private static Pageable request(int page, int size) {
        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "page must be non-negative; size must be in [1, 100]");
        }
        return PageRequest.of(page, size, Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")));
    }
}
```

The service assumes the `customerId` scope has been established or authorized at an appropriate application boundary. A `customerId` predicate alone does not replace an entire access policy.

Both methods share the same filters and ordering, while callers explicitly choose whether total information is needed. This is a way of expressing business differences in the contract instead of fetching `Page` everywhere and discarding the total when unused.

### 7.2. List with Pageable Is Not Enough to Replace Slice

A method returning `List` may fit if only bounded content is needed. However, `List` does not provide `hasNext()` and does not state the total number of matching elements.

If calling `findListByCustomerIdAndStatus` with size 20 returns exactly 20 elements, it is still unknown whether a 21st row exists. Accurate continuation metadata cannot be inferred from that length alone.

## 8. Count Must Count the Exact Object the Page Returns

### 8.1. Example Declaring a Separate Count in JPA

With Spring Data JPA, both the data query and count query can be provided explicitly:

```java
@Query(
    value = "select o from PurchaseOrder o "
          + "where o.customerId = :customerId "
          + "and o.status = :status",
    countQuery = "select count(o) from PurchaseOrder o "
          + "where o.customerId = :customerId "
          + "and o.status = :status"
)
Page<PurchaseOrder> searchWithDeclaredCount(
        @Param("customerId") Long customerId,
        @Param("status") String status,
        Pageable pageable);
```

This method belongs in an appropriate JPA repository, using `org.springframework.data.jpa.repository.Query` and `org.springframework.data.repository.query.Param`. This `@Query` annotation belongs to the JPA module, not a generic annotation usable as-is across every type of data store.

In the example, `Pageable`'s `Sort` provides ordering for the data query per JPA's integration capabilities. The count query does not need to return entities and does not need the page's ordering clause.

Declaring `countQuery` specifies the expression used when counting is needed; it does not mean every call must execute a separate count regardless of valid module optimizations.

### 8.2. Count Conditions Must Preserve the Exact Scope

If the data query filters by customer, status, tenant, or visibility permissions, the count must also count the corresponding scope.

A query fetching 20 orders for the current customer while counting all orders in the system produces incorrect metadata. It can also leak total information outside the permitted viewing scope.

Use the same parameter semantics and filters. Do not copy only part of the conditions assuming count is a minor UI detail.

### 8.3. Joins Make Row Count Differ from Entity Count

If an order has multiple matching line items, a join can produce multiple intermediate rows for the same order. The content query might return distinct entities, whereas a naive count counts joined rows.

Clarify the result unit:

- Order.
- Line item.
- Association pair.
- Aggregated group.

In a simple model with a `Long` id, counting distinct orders may require an expression like `count(distinct o.id)` in an appropriate query. Do not apply that formula mechanically if the actual requirement is to count groups or if the key structure differs.

An aggregate query with `GROUP BY` also needs to clarify whether the total is the number of groups or the number of input entities. Those two values are not interchangeable.

### 8.4. A Correct Count Does Not Fix Every Content Query Issue

Collection fetch joins combined with pagination can run into problems with rows read, limits, or provider handling. Writing a proper separate count query does not automatically make that data query suitable for all cases.

You may need to change the fetch plan, use projections, or design a two-step approach fetching identifiers first and then loading data. Each approach must preserve ordering, filters, and accurate metadata, and be verified with the actual module and provider.

## 9. Implementing Slice Manually in a Fragment

When the repository already supports a query method returning `Slice`, use that mechanism. For fragments needing custom query control, you can apply the read-one-extra-element pattern.

Algorithmic steps:

1. Validate the pagination request and enforce size limits per policy.
2. Apply the same filters and ordering to the query.
3. Use an appropriate offset or continuation position.
4. Read at most `size + 1` elements using the data store mechanism.
5. Use the extra element to determine `hasNext`.
6. Put only the first `size` elements into the `Slice` content.

A helper converting properly fetched results into a `Slice` could look like:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;

public final class SliceResults {
    private SliceResults() {
    }

    public static <T> Slice<T> fromFetched(
            List<T> fetched, Pageable pageable) {
        Objects.requireNonNull(fetched, "fetched");
        Objects.requireNonNull(pageable, "pageable");
        if (pageable.isUnpaged()) {
            throw new IllegalArgumentException("A paged request is required");
        }

        int size = pageable.getPageSize();
        boolean hasNext = fetched.size() > size;
        int end = Math.min(size, fetched.size());
        List<T> content = new ArrayList<>(fetched.subList(0, end));

        return new SliceImpl<>(content, pageable, hasNext);
    }
}
```

The helper assumes the preceding query already read the right data slice at the requested position and attempted to read one extra element. It does not query the DB itself, does not apply offset, does not limit the query, and cannot verify those behaviors from the input `List` alone.

Do not read an entire large result set and then use the helper to slice in memory and call that a `Slice` optimization. Avoiding a count means little if the implementation still loads all data.

Nor should you call the helper with a `List` limited to exactly `size` and expect `hasNext` metadata to always be accurate. Without evidence of an extra element, the helper cannot know about an unfetched row.

## 10. API Contract When Returning Page or Slice

An API can use a dedicated DTO to make the exposed metadata explicit. For example, a first page with size 2 and 5 total orders:

```json
{
  "items": [{"id": 101}, {"id": 102}],
  "page": 0,
  "size": 2,
  "hasNext": true,
  "totalElements": 5,
  "totalPages": 3
}
```

If the API only provides a `Slice`:

```json
{
  "items": [{"id": 101}, {"id": 102}],
  "page": 0,
  "size": 2,
  "hasNext": true
}
```

Do not fill in `totalElements = 0` simply because the total is unknown. Zero means total information exists and equals zero; it is not a generic placeholder for "not computed".

If an estimated total or a total computed at a different time is available, use a contract with a clear name and meaning, such as an estimated field or statistics timestamp. Do not turn an estimate into `Page`'s total such that users assume the same accuracy as a live count.

### 10.1. Map Preserves Metadata, Filtering Can Alter Semantics

`Page` and `Slice` provide a `map` mechanism for transforming elements. For example, a record DTO using Java 17 or higher:

```java
public record OrderItem(Long id, BigDecimal total) {
}
```

Mapping a `Page`:

```java
Page<OrderItem> result = page.map(order ->
        new OrderItem(order.getId(), order.getTotal()));
```

The record needs to import `java.math.BigDecimal`. Mapping preserves the content contract and corresponding metadata; mapping itself does not require a new count. Data access inside the mapper still needs to avoid triggering unintended relationship loading.

Conversely, fetching content and then filtering out some orders can cause the displayed count to no longer match the unit of `total` or `hasNext`. If that condition determines which elements are allowed to be returned, it usually belongs in the appropriate query before pagination.

### 10.2. Do Not Fabricate a Page Total from a Slice

A `Slice` with 20 elements does not prove the total is 20. Building a `Page` from a `Slice`'s content and using the content size as the total will corrupt total page counts and navigation.

If `Page` is genuinely needed, there must be a sound basis for determining the total. If total is not needed yet, keep the `Slice` contract instead of populating fake metadata just to fill a response shape.

## 11. Exact Totals in the Context of Changing Data

### 11.1. Two Queries Can Observe Two States

The data query and count query may run at different moments. If data is inserted, deleted, or changes status between the two steps, content and total may not reflect the same snapshot.

A read-only transaction does not automatically guarantee every database engine and isolation level provides the same snapshot across all statements. Clarify the transaction contract and data store capabilities if this consistency matters.

Having a total does not mean a record is guaranteed to still exist when the user opens the next page or performs a subsequent write operation.

### 11.2. Slice Also Holds Information Only at That Read

`hasNext = true` is evidence that more data existed under that retrieval mechanism at query time. A subsequent request can still observe changes if records were deleted or no longer match the filter.

Similarly, `hasNext = false` does not guarantee new data will never be inserted afterward. Read metadata within the scope of that point in time and query criteria.

### 11.3. Out-of-Bounds Pages Can Be Empty Even When Total > 0

Suppose there are 75 elements and size is 20; pages containing data are numbered 0 through 3. If a user requests page 4, the content may be empty while a `Page` still reports total 75 when the total is computed.

Therefore, `page.getContent().isEmpty()` does not prove the entire filter has no matches. With a `Slice` lacking a total, an empty slice is also insufficient to distinguish between causes such as an out-of-bounds request or recently changed data.

The API must decide how to handle out-of-range requests: return empty content, return a contract-defined error, or guide the user to an appropriate position. That policy cannot be inferred from the return type alone.

## 12. Avoiding Count Does Not Mean Avoiding Deep Offsets

A `Slice` fetched with `PageRequest.of(10000, 20, sort)` can still use a large offset. The data store may have to do considerable work to locate or skip the preceding portion of results.

Therefore, separate the two goals:

- Avoiding computing the total when unnecessary: consider `Slice`.
- Avoiding the cost and characteristics of deep offsets: consider key-based continuation or cursors if supported by the module.

An appropriate `Window` or scrolling mechanism can address part of the continuation-reading problem, though support level, sort requirements, and limits belong to the module. It does not provide an exact total for free.

For jobs processing an entire dataset, also consider pause/resume capability, tracking continuation position, and the effect of data changing during execution. Simply replacing `Page` with `Slice` does not complete the design of a large read workflow.

## 13. Choosing According to Product Needs

| Need | Contract to consider | Costs or limits to accept |
| --- | --- | --- |
| Display total, page count, jump to last page | Page | Must compute accurate total, may incur significant count work |
| "Load more" button or read next slice | Slice | No total page count or total element count |
| Return only a bounded subset | List with an appropriate limiting mechanism | No accurate `hasNext` from full size alone |
| Need total only when user explicitly asks | Separate content and statistics operations per contract | Total has a timestamp and scope to clarify |
| Approximate numbers acceptable | DTO with explicit estimated metadata | Do not call an estimate the exact total of the same snapshot |
| Continue reading in large datasets, deep pages | Module-supported scrolling/keyset/cursor | Specific requirements on keys, sort, and navigation capabilities |

`Page` is not the wrong choice if the user needs the total and the count cost is acceptable. Nor is `Slice` the better choice in every scenario: it omits information that some interfaces require.

You can use `Page` for an admin search screen and `Slice` for a news feed in the same application. There is no need to force every repository into a single return type when callers ask different questions.

## 14. Evaluating Performance and Correctness Together

In a real project, when comparing `Page` and `Slice`, keep the following identical:

- Filter criteria and access scope.
- Requested ordering, size, and position.
- Shape of returned data and how relationships are loaded.
- Representative data, including volume and value distribution.

Only then isolate the intended difference: whether the total is computed.

Things worth observing can include content query time, count time, rows processed, additional queries triggered by relationships, and mapping cost. Fewer queries do not guarantee a faster request in all situations.

Do not conclude `Slice` improves count cost based only on a tiny dataset. Nor attribute every difference to the count if the two execution paths select different columns, joins, or sizes.

If the framework skips the count in a specific `Page` case, also test a case where the count truly must be computed. If data is always smaller than size, there is not enough evidence for the cost of a multi-page search path.

## 15. Meaningful Verification Cases

| Case | What to protect |
| --- | --- |
| No matching elements | Empty content and metadata matching the contract |
| Fewer than size elements | Slice does not report continuation when no extra data exists |
| Exactly size elements, no trailing rows | Do not infer `hasNext = true` just from matching size |
| Size + 1 elements | Content has only size elements, `hasNext = true` |
| Multiple pages with short tail | No lost or duplicate elements on stable data and deterministic sort |
| Multiple equal primary sort values | Tie-breaker key disambiguates order cleanly |
| Join query multiplying row count | Total counts the exact result unit |
| Tenant or visibility filter present | Count and content share the exact same scope |
| Page beyond the end | Do not confuse empty content with overall total equal to 0 |
| Mapping to DTO | Preserve metadata when mapping one-to-one |
| Switching Page to Slice | API contract and consumers adjusted appropriately |
| Complex query path | Auto-generated or declared count executes accurately on data store |

Unit-testing the Java helper can protect the extra-element trimming logic. It does not prove the query before the helper applied offset, limit, and sort correctly. Those properties require integration tests appropriate for the module.

Regarding performance, observe actual queries and execution plans when needed, rather than locking tests to assumptions like "every Page is always two queries" or "every Slice is always one query".

## 16. Self-Assessment Scenarios

### A. Interface Does Not Use Total

The repository returns `Page`, but the controller only sends content and `hasNext`. The team wants to drop the count query by changing the variable type in the controller to `Slice`.

Explain why this change is insufficient. Identify where the contract must change and which parts of the API need to be rechecked.

### B. Full List Does Not Prove a Next Page

A method returning `List` receives size 20. The author sets `hasNext = list.size() == 20`, while the entire filter has exactly 20 results.

Point out the wrong metadata and how to gather sufficient evidence to return an accurate `Slice`.

### C. Counting Join Rows Instead of Counting Orders

An order has three line items matching the filter. The content query returns each order once, but the count counts three joined rows for that order.

Identify the unit to count and how to redesign the count. Explain why merely optimizing count latency without fixing its semantics still leaves `Page` wrong.

### D. Slice on a Very Deep Page Is Still Slow

After switching `Page` to `Slice`, a request at page 10,000 still takes a long time even though the count was removed.

Distinguish total cost from offset cost. Specify what data to observe and which continuation mechanisms can be evaluated based on module capabilities.

### E. Setting Total Equal to Slice Size

An adapter constructs a response with total from `slice.getNumberOfElements()` to preserve the old API shape. The first result has 20 elements, while the actual filter spans multiple pages.

Explain what information was fabricated and the right choice between keeping `Page` with a real total or changing the API contract to `Slice`.

### F. Data Changes Between Content and Count

An order is inserted after the content query runs but before the count runs. The two metadata parts do not reflect the same state.

Identify the consistency requirement to clarify. Explain why merely adding read-only is insufficient to guarantee every environment shares the same snapshot.
