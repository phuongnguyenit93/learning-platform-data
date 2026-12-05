# page size, offset, and sort order

A pagination request needs to clarify three things: how many results to fetch at most each time, which position to start from, and according to what ordering that position is determined. If only a page number is passed without agreeing on page size and sort, the same number can point to different datasets.

In the **Pagination** chapter of **SPRING_DATA_COMMONS**, this lesson explains the relationship between page size, page index, offset, and sort order. The examples use `PageRequest`, `Pageable`, and `Sort` from Commons; execution details handled by JPA, drivers, or stores are clearly distinguished so pagination is not mistaken for slicing a preloaded list in Java.

## 1. Four Concepts to Keep Separate

| Concept | Meaning | Example |
| --- | --- | --- |
| Page index | Page index according to the API convention | `0` is the first page in `PageRequest` |
| Page size | Maximum number of elements requested for one page | `4` |
| Offset | Number of positions to skip before the desired result slice | Page index `2`, size `4` has offset `8` |
| Sort | Ordering that determines positions in the result set | `createdAt DESC, id DESC` |

Page size is not the total number of results. Offset is not an entity id. Page index is not the offset.

For example, entity ids might be `1001`, `1007`, `2090`; an offset of `2` still simply means skipping the first two results in the order under consideration, not starting at the entity whose id equals `2`.

### Logical Model

```text
All queryable data
             |
             v
Filter by the right predicate and business scope
             |
             v
Sort the entire matching set by the chosen keys
             |
             v
Skip offset positions
             |
             v
Take at most page size elements for the page content
```

This is the semantic order. A store may use indexes, plan optimizations, or other execution mechanisms without necessarily materializing the entire intermediate set as shown in the diagram.

## 2. The Offset Formula in PageRequest

`PageRequest` uses a `0`-based page index:

```text
offset = pageIndex × pageSize
```

Example with page size `4`:

| Page index | Displayed page if UI is 1-based | Offset |
| --- | --- | --- |
| `0` | `1` | `0` |
| `1` | `2` | `4` |
| `2` | `3` | `8` |
| `3` | `4` | `12` |

Offset only has complete meaning when accompanied by filters and sort. "Skip eight orders" does not specify which eight orders without knowing the ordering and the tenant/status scope.

### PageRequest Does Not Take Offset as Its First Argument

```java
PageRequest.of(2, 4);
```

This creates a request for page index `2`, size `4`, corresponding to offset `8`. It does not create a request starting at offset `2`.

A common mistake is when an API receives `offset = 20`, `size = 10` but calls:

```java
PageRequest.of(20, 10);
```

The result is offset `200`, not `20`.

### Offset in Commons Has Type long

`Pageable.getOffset()` returns `long`. This allows expressing the product of page index and page size without keeping the result in an `int`.

If computing manually, avoid multiplying two `int` values first before assigning to `long`:

```java
long wrong = pageIndex * pageSize;
long offset = (long) pageIndex * pageSize;
```

The first line can overflow in `int` multiplication before assignment. Once you have a `Pageable`, you should usually read `getOffset()` directly instead of recalculating it in multiple places.

Having `long` in the abstraction does not mean every provider or driver accepts arbitrarily large offsets. For instance, traditional JPA pagination APIs have their own numeric type limits at the execution level. A value valid in `PageRequest` may still exceed a backend's capability or be unsuitable for practical performance.

## 3. Reading a Concrete Result Set

Suppose after filtering by the right tenant and status, the determined order is:

```text
61, 60, 59, 58, 57, 56, 55, 54, 53, 52, 51
```

These are the ids in query order, not a rule that all ids must be consecutive. The result set has `11` entities, and page size is `4`.

| Page index | Offset | Id content | Actual element count |
| --- | --- | --- | --- |
| `0` | `0` | `61, 60, 59, 58` | `4` |
| `1` | `4` | `57, 56, 55, 54` | `4` |
| `2` | `8` | `53, 52, 51` | `3` |
| `3` | `12` | Empty | `0` |

This can be visualized as index intervals with an exclusive upper bound:

```text
Page 0: [0, 4)
Page 1: [4, 8)
Page 2: [8, 12), but data only goes up to position 10
```

The framework does not fabricate an extra entity so the last page has four elements. Page size is the requested size, while the actual number of elements depends on the remaining data.

An out-of-bounds page request can typically yield empty content depending on how the module executes the query, as `PageRequest` does not know the total count on its own to reject it or jump back to the last page. Application policy may define how to represent this out-of-range case, but it should be kept separate from creating a structurally valid page request.

## 4. Creating a Pageable with an Explicit Order

Suppose the `PurchaseOrder` domain has these Java properties:

| Property | Type | Role |
| --- | --- | --- |
| `id` | `Long` | Unique identifier |
| `tenantId` | `String` | Organization scope |
| `status` | `OrderStatus` | Business status |
| `createdAt` | `Instant` | Creation timestamp, assumed non-null |
| `total` | `BigDecimal` | Total amount |

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

**Spring Data JPA** example, with entity and infrastructure appropriately mapped/configured:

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

Caller:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Sort order = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));

PageRequest request = PageRequest.of(0, 4, order);

Page<PurchaseOrder> page = repository.findByTenantIdAndStatus(
        "tenant-a", OrderStatus.PAID, request);
```

Input values that can be inspected directly:

```java
request.getPageNumber(); // 0
request.getPageSize();   // 4
request.getOffset();     // 0L
request.getSort();       // createdAt DESC, then id DESC
```

Property names in `Sort` are Java names according to the entity query mapping, not automatically converted to SQL column names like `created_at`.

`Pageable` already carries sort. Do not design a signature that simultaneously accepts both `Pageable` and a separate `Sort` to jointly drive queries under standard repository mechanisms.

## 5. Why Is Sort a Required Part of Page Meaning?

### 5.1. Without Sort, Position Has No Business Contract

```java
PageRequest.of(0, 4);
```

This request does not inherently mean "the four newest orders". Never assume a store's default order is insert order, id order, or creation time.

If the caller needs a list that can be traversed consistently over unchanged data, a clearly defined set of keys is required.

### 5.2. One Key May Not Be Enough

Sorting by `createdAt DESC` still leaves the order undefined among orders sharing the same timestamp. Adding a unique key such as `id DESC` breaks ties in that group:

```text
createdAt DESC, id DESC
```

The timestamp key determines the primary priority; `id` only breaks ties when timestamps are equal. Changing it to `id DESC, createdAt DESC` is a different request.

Combining multiple keys does not automatically fix null ordering, collation, or module limitations. The main example assumes keys have valid values and are sorted properly by the store per mapping.

### 5.3. Sorting Must Happen Before Slicing Semantically

Suppose unsorted data has total amounts:

```text
A:90, B:10, C:80, D:20, E:70, F:30
```

Taking the first three elements and then sorting in Java gives:

```text
B:10, C:80, A:90
```

Whereas the first page of the entire dataset sorted by total amount ascending must be:

```text
B:10, D:20, F:30
```

The two results differ because one only sorts the sliced portion, while the other selects a page from a globally sorted set.

Therefore, do not fetch an unsorted page from the store and then sort the page content to claim it is paginated by that criterion. The sort requirement must be passed into the module's appropriate query mechanism.

## 6. Request Metadata Differs from Result Metadata

With `Page`:

```java
page.getSize();             // Requested page size
page.getNumberOfElements();// Actual number of content elements
page.getNumber();           // Page index
page.getTotalElements();    // Total results per metadata
page.getTotalPages();       // Total pages per metadata
page.hasNext();            // Whether there is a next page per Page contract
```

In the example with total `11`, size `4`, page index `2`:

```text
getSize()             = 4
getNumberOfElements() = 3
getNumber()           = 2
getTotalElements()    = 11
getTotalPages()       = 3
hasNext()            = false
```

These numbers assume stable data and a count operation with the same predicate as the content query.

### Page Size Does Not Decide Whether a Count Is Needed

The return type also determines metadata:

| Contract | Partial content | Total count | How to know if more follows |
| --- | --- | --- | --- |
| `Page<T>` | Yes | Has total metadata | Per page and total contract |
| `Slice<T>` | Yes | Does not require total like Page | Usually fetches extra info, such as one extra element |
| `List<T>` with Pageable if supported by module | Yes | Not provided | No continuation metadata from List type alone |

With `Slice`, a requested page size of `4` does not mean the store is only allowed to read four rows: the implementation may read more to determine `hasNext`, then return only four content elements.

With `Page`, the framework may need a separate count query or infer the total in certain cases. Do not claim that every page request always executes exactly two queries.

## 7. UI Page Convention Must Be Converted Once

UIs often display page `1`, whereas `PageRequest` uses index `0`. If the application's API is designed to accept 1-based page numbers, it can convert at a clear boundary:

```text
pageIndex = pageNumberFromOne - 1
```

Java helper example:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

static Pageable fromOneBasedPage(int pageNumberFromOne, int size) {
    if (pageNumberFromOne < 1) {
        throw new IllegalArgumentException("page must start at 1");
    }
    if (size < 1 || size > 100) {
        throw new IllegalArgumentException("size must be between 1 and 100");
    }

    Sort order = Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.desc("id"));

    return PageRequest.of(pageNumberFromOne - 1, size, order);
}
```

The limit `100` is an illustrative application policy, not a fixed Commons limit.

It must be agreed whether the API accepts `0`-based indices or `1`-based page numbers. If a web argument resolver is already configured to convert before supplying `Pageable`, the service layer must not subtract one a second time.

Do not silently turn every invalid page number into the first page if the API contract requires reporting an error. Input handling is a public application decision and should not depend accidentally on where `PageRequest` is constructed.

### Structural Conditions of PageRequest

- Page index must be non-negative.
- Page size must be greater than zero.
- When providing `Sort`, use a valid value such as `Sort.unsorted()` instead of `null` if no sorting is desired.

Size `0` does not mean "fetch all". If an operation is genuinely permitted to be unpaged, Commons provides `Pageable.unpaged()` for that contract. Do not replace unpaged execution with a huge size number and treat the two as equivalent.

When handling a `Pageable` that might be unpaged, check `isPaged()` or `isUnpaged()` before assuming getters such as offset/page size have the same access semantics as a paged request.

## 8. Not Every Offset Can Be Represented Exactly by PageRequest

Suppose an API receives:

```text
offset = 25
size   = 10
```

If you calculate:

```text
pageIndex = offset / size = 2
```

and then use `PageRequest.of(2, 10)`, the actual offset is `20`. Five positions have been shifted compared to the original request.

To convert an offset accurately into a `PageRequest` with the same size, you need:

```text
non-negative offset
positive size
offset divisible by size
resulting pageIndex within supported type/capability range
```

If it is not divisible, do not round silently while still advertising that the offset is preserved. You can:

- Design the API to accept page index and page size instead of an arbitrary offset.
- Use an offset/limit mechanism that the module or custom implementation actually supports.
- Design cursor-based continuation if appropriate for the requirements.

A custom `Pageable` must also obey the contract and module capabilities; do not simply implement an offset getter and assume all navigation and metadata will work properly.

## 9. Changing Page Size or Sort Changes the Current Viewing Position

### 9.1. Keeping Page Index Does Not Keep Offset

With page index `2`:

| Page size | Offset |
| --- | --- |
| `4` | `8` |
| `6` | `12` |
| `10` | `20` |

Changing size from `4` to `6` while keeping index `2` shifts the starting point from position `8` to position `12`. That is not the same data window.

An intuitive UI policy is to return to the first page when changing size. If the product wants to keep an entity anchored at the current viewing position, explicit anchor behavior must be designed; dividing by the new offset does not always place that exact entity at a page boundary.

### 9.2. Keeping Index When Changing Sort Does Not Keep the Same Content

Page `2` by `createdAt DESC` differs from page `2` by `total DESC`. Page index is not an identifier independent of sort.

Similarly, changing tenant, status, or other filters changes the result set. The application needs to decide whether to reset to the first page or handle the current position according to a specific policy.

### 9.3. Navigation Should Preserve Related Request Parameters

With `PageRequest`, you can use navigation instead of reconstructing incomplete parameters:

```java
Pageable next = request.next();
Pageable first = request.first();
Pageable previous = request.previousOrFirst();
```

These operations adjust the position according to the request's contract and preserve the corresponding size/sort. They do not call the store and do not confirm that the target page has data.

If you have a `Page` or `Slice`, use `hasNext()` before proceeding based on result metadata when that fits the caller's needs. Do not treat the ability to construct a next `Pageable` as proof that more results exist.

## 10. Data Changing Between Two Reads

Suppose the fixed order is:

```text
61, 60, 59, 58, 57, 56, 55, 54, 53, 52, 51
```

The caller reads the first page of size `4`: `61, 60, 59, 58`.

A new order `62` is inserted and appears before them:

```text
62, 61, 60, 59, 58, 57, 56, 55, 54, 53, 52, 51
```

Page index `1` skips four positions and returns `58, 57, 56, 55`. Entity `58` already appeared on the previous page.

This can happen even when the sort has a unique tie-breaker key. A complete key set resolves ambiguity among equal values, but does not create a snapshot across multiple queries.

Distinguish between:

| Requirement | Mechanism to evaluate |
| --- | --- |
| Deterministic ordering on the same data | Complete sort, usually with a unique final key |
| Resuming from a marker instead of skipping positions | Seek/keyset/scrolling per module capability |
| Viewing the same data version while traversing | Transaction, snapshot, or fixed watermark suitable for the store |

For interactive screens, some drift between pages may be an acceptable characteristic. For exports or processing jobs that must not miss items, design appropriate consistency levels and continuation mechanisms rather than simply increasing page size.

`Page` total metadata also does not guarantee that content and count are read from a shared snapshot; that depends on execution behavior and transaction boundaries.

## 11. Page Size Cost and Offset Cost Belong to Different Dimensions

### 11.1. Large Page Size Increases Data Volume Per Call

Increasing size can reduce the number of calls, but it increases:

- The number of entities or projections to map.
- Data transferred between store, application, and caller.
- Memory needed to hold the current content.
- Relationship loading work depending on mapping.

There is no single best page size for all applications. Choose based on usage needs and measure on realistic data shapes. A screen displaying only a few dozen rows rarely needs a massive page payload just because the backend allows creating that request.

### 11.2. Deep Offsets Can Be Expensive Even with Small Size

```text
pageIndex = 100000
pageSize  = 20
offset    = 2000000
```

The request returns at most twenty elements, yet it may force the store to traverse or discard many results before reaching the desired position. Exact cost depends on execution plan, indexes, and backend; there is no universal guarantee that it is always linear or always cheaply optimized.

Changing `Page` to `Slice` can avoid the need for a total count, but does not eliminate deep offsets on its own. If the access pattern remains offset-based, the positioning cost remains.

### 11.3. Sort and Indexes Must Be Evaluated Together with the Predicate

A query filtering by tenant/status and then sorting by timestamp/id must be evaluated in that entire shape. An unsuitable index can force the store to sort a large set before returning a page.

Bounded pagination does not mean reading only the exact number of entities in page size. Joins, relationship fetches, grouping, and counts can make the actual work much larger.

## 12. The Paginated Unit Must Be Identified by Store and Query

Commons describes the general request and result types, while the module decides how to apply them.

| Context | What to confirm |
| --- | --- |
| JPA derived query on entity | Supported predicates, sort, offset/limit, and result types |
| JPA join or one-to-many fetch | Intermediate row count, duplicate entities, limits, and counting the right business unit |
| Declared JPQL/SQL | Paging/sort application mechanism, count query, and provider/version limits |
| Document store or search engine | Sort capabilities, deep access limits, and module continuation mechanisms |
| Reactive repository | Supported publisher shapes; Pageable does not automatically create Page metadata |
| Scrolling API | Distinguish offset/keyset and continuation position conventions from page index |

For example, an order has multiple line items. If a query returns joined rows, "size equals 4" must be understood according to the result unit produced by the module/provider, not automatically assumed to mean four distinct orders across every fetch shape.

Projections can reduce returned data fields if supported by the module, but they do not fix wrong filters, counts, or limiting units. Auditing metadata also does not automatically add default sorting or create a snapshot.

If keyset or a backend cursor is needed, confirm API support. Do not substitute an arbitrary token for a numeric offset and treat it as the same `PageRequest` contract.

## 13. Common Pitfalls

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| UI first page fetches the second slice | Mixing 1-based page numbers with 0-based indices | Convert exactly once at the chosen boundary |
| API offset 20 results in query offset 200 | Passing offset into the page index argument | Review the formula and input contract |
| Offset shifts when not divisible by size | Rounding division to construct a PageRequest | Do not advertise an inaccurate conversion |
| Last page with fewer elements treated as an error | Confusing requested size with actual element count | Use `getNumberOfElements()` for current content |
| Changing size jumps content far away | Keeping index while offset changed | Reset page or design explicit anchor behavior |
| Records with equal timestamp swap order | Missing tie-breaker key | Add a disambiguating key, keep the same sort across pages |
| Each page is sorted, but the overall list is wrong | Sorting in Java after the store already sliced the page | Push sort into the query semantically before slicing |
| Duplicates despite full sort | Data changed between offset reads | Evaluate consistency and continuation mechanism |
| Small size, yet deep pages remain slow | Large offset or expensive sort/count | Inspect query plan and suitable keyset capabilities |
| Size 0 used to fetch all | Confusing unpaged request with invalid size | Explicitly use an allowed unpaged contract |

## 14. Meaningful Integration Checks

When introducing a paginated method into an application, fixtures should expose position and ordering bugs:

| Case | What to verify |
| --- | --- |
| First page index 0 | Offset equals 0 and fetches the exact first elements per sort |
| Second page | Skips exactly page size positions, not using page index as offset |
| Partial last page | Content shorter than size is still valid |
| No matching data | Empty content, metadata matches result contract |
| Out-of-bounds page | Out-of-range behavior matches application policy |
| Duplicate primary sort key values | Tie-breaker key keeps deterministic order on unchanged data |
| Entities with wrong tenant/status | Do not leak into content or count |
| Changing page size | New offset and position match chosen policy |
| Invalid input | Handled at the right boundary without silently changing meaning |

With an `11`-element dataset and size `4`, test all three pages that have data, not just the first page. Assert id order as a sequence, not merely set equality.

If testing pagination through an API, add a `1`-based page convention case and verify the service does not convert a second time. If the API accepts offset, include a case where offset is not divisible by size to prevent unintended rounding conversions.

Concurrent data change scenarios should be tested separately according to consistency requirements. Do not use a static fixture stepping through all pages to claim the system never duplicates or skips items under updates.

## 15. Practice Exercises

### Exercise 1: Calculating Offset

With `PageRequest.of(3, 25)`, what is the offset? If the UI says "the third page", what index is needed under a `1`-based display convention?

**Hint:** The first request has offset `75`. The UI's third page corresponds to index `2`, size `25`, offset `50`.

### Exercise 2: Converting an Arbitrary Offset

An API receives offset `25`, size `10`. Can `PageRequest.of(2, 10)` be used while preserving the exact meaning?

**Analysis:** No. That request has offset `20`. Either change the contract or use a mechanism that supports arbitrary offsets, instead of rounding silently.

### Exercise 3: Changing Page Size

The caller is at index `2`, size `4`, and switches to size `6` while keeping the index.

**Analysis:** The offset changes from `8` to `12`. If the requirement is to return to the start of the list after changing size, reset the index to `0`. If wanting to keep an entity anchored, design another explicit behavior.

### Exercise 4: Sorting After Fetching a Page

A service fetches four unsorted entities, then calls sort by total amount in Java to display "the four orders with the lowest total".

**Analysis:** The service merely picked four entities and sorted them; it has not selected the four smallest entities from the entire matching set. Push the ordering into the query and include a tie-breaker key if total amounts can be equal.

### Exercise 5: Page Size and Total

A stable result set has `11` entities, size `4`, currently reading index `2`.

**Hint:** Content has three elements, offset equals `8`; with `Page` and a proper count, total elements is `11`, total pages is `3`. Requested size remains `4`.

## 16. Key Takeaways

- `PageRequest` uses a `0`-based page index; offset equals page index times page size and is not an entity id.
- Page size is the requested size, not the total data or a guarantee that the last page will always be full.
- Predicate and sort semantically define the ordered set before offset/limit is applied.
- A sufficiently disambiguating set of keys keeps ordering clear on unchanged data, but does not create a snapshot when data changes.
- Changing size, sort, or filters can change the meaning of the same page index; API conventions must be converted at one clear place.
- `Page`, `Slice`, `List`, deep offset access, and scrolling have different contracts and costs that must be evaluated by actual module and store.
