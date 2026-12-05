# PageImpl, SliceImpl, and Constructing Results Manually

Repositories can return `Page<T>` or `Slice<T>` when the store module supports it. In many other cases, the application executes queries itself, calls a search service, or processes an existing dataset. In those situations, `PageImpl` and `SliceImpl` are implementation classes in Spring Data Commons that can be used to wrap the results.

The most important point: **these two classes take already-prepared content; they do not query, filter, sort, or slice pages from the passed list themselves**.

To construct results properly yourself, separate two tasks:

1. Fetch the right slice of data according to the pagination contract.
2. Construct metadata that matches that data source.

After this lesson, you should be able to:

- Choose `PageImpl` when a reliable total element count is available and `SliceImpl` when only continuation capability is needed.
- Use the right constructor and distinguish requested size from actual element count.
- Create a page from an in-memory snapshot without slicing at the wrong offset.
- Create a slice using the read-one-extra-element technique.
- Keep filters, ordering, total count, and access scope consistent.
- Recognize the limits of manually constructing metadata and how to handle edge cases.

## 1. Page and Slice Differ in What Information Must Be Known

| Type | Core information | What the application must supply when constructing manually |
|---|---|---|
| `Slice<T>` | Current content, request description, whether there is a next slice | `content`, `Pageable`, `hasNext` |
| `Page<T>` | Slice information plus total element count / page count | `content`, `Pageable`, `total` |

`Page` extends the `Slice` contract. Therefore a page also has methods like `hasNext()`, while adding total metadata.

`PageImpl` implements `Page`. `SliceImpl` implements `Slice` and does not have `getTotalElements()` or `getTotalPages()`.

### 1.1. If You Do Not Need the Total, Do Not Fabricate One

If the source only indicates "there is more data following", that is sufficient to construct a proper slice. It is not sufficient to construct a page with an accurate total.

Approaches like using `content.size()` as the total, or assigning a huge number so `hasNext()` is always true, distort the semantics of the page contract.

Conversely, if the UI needs the total number of pages to jump directly to the last page, slice does not provide that information. Either an appropriate total source is needed, or the UI requirement must change.

### 1.2. Pageable Is a Request Description

With:

```java
Pageable request = PageRequest.of(2, 10);
```

the meaning is:

- Page index equals 2, starting from 0.
- Requested size equals 10.
- Offset equals 20.

When querying manually, the application must apply that offset and limit to the right dataset. Passing `request` to a constructor does not replace the data-fetching step.

## 2. Constructors and Their Responsibilities

Common imports used:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;
import org.springframework.data.domain.Sort;
```

### 2.1. PageImpl with Full Metadata

```java
Page<OrderRow> page =
    new PageImpl<>(content, request, totalElements);
```

Where:

- `content` is the content of the current page.
- `request` describes the page and ordering used to fetch the content.
- `totalElements` is the total number of elements in the entire matching set, not the number of elements on the page.

### 2.2. SliceImpl with Continuation Flag

```java
Slice<OrderRow> slice =
    new SliceImpl<>(content, request, hasNext);
```

The constructor receives the `hasNext` flag from the caller. It does not ask the store whether more elements remain.

### 2.3. Content-Only Constructors

```java
Page<OrderRow> wholePage = new PageImpl<>(allRows);

Slice<OrderRow> wholeSlice = new SliceImpl<>(allRows);
```

These forms use an unpaged description. For a page, the list is treated as the entire result, with the total based on the list's element count. For a content-only slice, no next slice is declared.

Do not use a single-argument constructor to represent a slice of remote results and expect it to remember an offset or total that was never supplied.

### 2.4. Constructors Do Not Automatically Slice Lists

Misguided example:

```java
// allRows holds 500 elements.
// The constructor does not automatically pick the first 20 elements.
Page<OrderRow> wrong =
    new PageImpl<>(allRows, PageRequest.of(0, 20), 500);
```

The object may carry requested size metadata of 20 while its actual content still contains 500 elements.

You must slice the proper content beforehand, or better yet, fetch only the exact page from the source when data is large.

Both classes require non-null, valid `content` and `Pageable`. However, the constructor accepting those values does not prove they are semantically consistent.

## 3. Reading Metadata of a Manually Constructed Result

Suppose:

```text
request: page = 2, size = 10
content: 5 elements
total:   25
```

When constructing an appropriate page:

| Method | Value / meaning |
|---|---|
| `getNumber()` | 2 |
| `getSize()` | 10, requested size |
| `getNumberOfElements()` | 5, actual element count |
| `getTotalElements()` | 25 in this consistent example |
| `getTotalPages()` | 3 |
| `hasPrevious()` | There is a previous page based on current index |
| `hasNext()` | No more pages per total metadata |

Do not equate `getSize()` with `getNumberOfElements()`. A last page having fewer elements than the requested size is normal.

With slice, `hasNext()` reflects the flag passed at construction. With page, continuation is derived from page number and position against total metadata.

### 3.1. Metadata Does Not Automatically Run the Next Query

`nextPageable()` returns the description of the next request per the result contract. It does not fetch data itself.

The typical flow is:

```text
receive slice/page
    → check hasNext()
    → get next page description
    → call data source again
```

Do not use `nextPageable()` while ignoring whether a next slice exists; at the end of results, it no longer represents a normal next page for continuing indefinitely.

## 4. Before Slicing a Page, Define the Logical Dataset

A semantically sound flow:

```text
Access scope and filters
       ↓
Deduplicate/group if the use case requires
       ↓
Deterministic ordering
       ↓
Offset and limit
       ↓
Wrap in PageImpl or SliceImpl
```

The total count must refer to the element set at the same level as `content`.

For example:

- If content is distinct orders, count must count orders, not multiplied join rows.
- If content is grouped by status, total must refer to the number of groups if the API paginates groups.
- If content belongs to one tenant, count must not include other tenants.
- Search filters applied in the data query must also be present in the total source.

### 4.1. Ordering Must Be Stable

Example ordering for orders:

```java
Sort order = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

Pageable request = PageRequest.of(0, 20, order);
```

Assuming `id` is unique and non-null, `id` serves as the tie-breaker when creation timestamps are equal.

`Sort` in metadata must describe the ordering actually executed. Merely attaching it to `PageImpl` does not re-sort the content.

Deterministic ordering still does not create an immutable snapshot. If data changes between two calls, offset pagination can be affected even when each call has an explicit sort.

## 5. Creating PageImpl from an In-Memory Snapshot

Suitable scenarios are small existing lists, bounded aggregated results, or data cached under an explicit snapshot.

The function below receives a list that is **already filtered and in the desired order**. It does not interpret `Sort` into a comparator itself.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;

public final class InMemoryPages {

    private InMemoryPages() {
    }

    public static <T> Page<T> fromOrderedSnapshot(
        List<T> orderedItems,
        Pageable pageable
    ) {
        Objects.requireNonNull(orderedItems, "orderedItems");
        Objects.requireNonNull(pageable, "pageable");

        List<T> snapshot = new ArrayList<>(orderedItems);
        long total = snapshot.size();

        if (pageable.isUnpaged()) {
            return new PageImpl<>(snapshot, pageable, total);
        }

        long offset = pageable.getOffset();

        if (offset >= total) {
            return new PageImpl<>(List.of(), pageable, total);
        }

        int fromIndex = (int) offset;
        int toIndex = (int) Math.min(
            total,
            offset + (long) pageable.getPageSize()
        );

        List<T> content = new ArrayList<>(
            snapshot.subList(fromIndex, toIndex)
        );

        return new PageImpl<>(content, pageable, total);
    }
}
```

### 5.1. Why Keep Offset as Type long?

`Pageable.getOffset()` returns `long`, whereas list indices use `int`.

Do not cast offset upfront. The function checks `offset >= total` first; only when it falls within the finite Java list is offset converted to an index.

The upper-bound addition also uses `long` to avoid performing `int` addition before converting types.

Examples using a valid `PageRequest` guarantee a non-negative page number and positive page size. If implementing `Pageable` manually, callers must maintain the corresponding invariants.

### 5.2. Example of a Partial Last Page

```java
List<Integer> orderedSnapshot = List.of(
    10, 20, 30, 40, 50, 60, 70, 80
);

Page<Integer> page = InMemoryPages.fromOrderedSnapshot(
    orderedSnapshot,
    PageRequest.of(2, 3)
);
```

Result:

```text
content              = [70, 80]
number               = 2
size                 = 3
numberOfElements     = 2
totalElements        = 8
totalPages           = 3
hasNext              = false
```

The list was already ordered before calling the function. The function does not sort numbers based on metadata.

### 5.3. Out-of-Range Page Still Preserves Real Total

With the same snapshot:

```java
Page<Integer> page = InMemoryPages.fromOrderedSnapshot(
    orderedSnapshot,
    PageRequest.of(4, 3)
);
```

Content is empty while total remains 8. Page number still reflects the request for page 4, without automatically changing into the last page.

The application must decide the API policy: return an empty page or report an out-of-range request. Do not silently replace the page number in metadata without changing the contract.

### 5.4. Copying the Container Is Not a Source Transaction Snapshot

`new ArrayList<>(orderedItems)` creates a container copy for more stable processing within the function. It does not start a transaction on the data source, does not lock the source, and does not deep-copy individual elements.

The caller must supply a list that can be copied safely. If mutable elements are modified concurrently, a list copy does not make the entire object graph immutable.

Result implementations should not be used as mutable lists for adding/removing/reordering via `getContent()`. Prepare the content before wrapping.

### 5.5. Do Not Use as Default Database Pagination

Loading millions of records and then slicing with `subList` may yield a correctly positioned data slice, but the read cost, memory, and latency are huge.

When the source supports pagination, push the data limit down to the source. In-memory helpers fit when the entire bounded set is already in memory by design.

## 6. PageImpl Can Adapt Total

`PageImpl` does not always treat the input `total` as an absolutely immutable value. The constructor has a mechanism to adapt the total in certain situations where content indicates we are in the final page region, in order to reduce inconsistencies between content and total.

Typical example:

```text
request: page = 2, size = 10, offset = 20
content: 5 elements
passed total: 23
```

Under this constructor mechanism, the total may be adjusted to:

```text
offset + actual element count = 20 + 5 = 25
```

Therefore, do not design code assuming `getTotalElements()` always equals the exact third argument in every case.

### 6.1. Adaptation Is Not Recounting the Source

The constructor does not open a count query and does not know the real database state. It only uses the passed-in information according to the implementation's rules.

It cannot fix every error, such as:

- Total counted from a different tenant.
- Content filtered down after fetching a window of data.
- Join query returning multiple rows for one order.
- Total is an estimate while the API promises an exact count.
- Content ordering or offset not matching `Pageable`.

If callers depend on adaptation details, check the project's implementation/version. By design, provide consistent metadata directly from the source.

### 6.2. Empty Content Does Not Prove Total Equals 0

A page past the last page can be empty while the entire set has many elements. The adaptation mechanism is not a rule that always replaces total with offset when content is empty.

For example, with total 25 and a page request far beyond the end, an empty page can be created preserving total 25.

`Page.empty(pageable)` is suitable when an empty page with total 0 is needed. Do not use it for every out-of-range empty page if the API needs to preserve a known non-zero total.

### 6.3. Inconsistent Total Makes Navigation Misleading

If a large total is passed while content is sparse due to a buggy query, the page may keep reporting remaining pages according to the total. If too small a total is passed to hide an uncounted state, metadata also stops representing the full set.

`PageImpl` is a result implementation, not a business-validation layer for all inputs.

## 7. Preparing a Source Contract for Custom Queries

To focus on Commons rather than store-specific SQL/JSON syntax, suppose the application has a custom-implemented port:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import org.springframework.data.domain.Sort;

public record OrderRow(
    long id,
    Instant createdAt,
    BigDecimal total
) {
}

interface OrderReadPort {

    List<OrderRow> fetch(
        String tenantId,
        String status,
        long offset,
        int limit,
        Sort sort
    );

    long count(String tenantId, String status);
}
```

The record examples assume Java 17 or higher. Packages, implementations, and connection configuration are omitted.

This port does not extend `Repository` and is not expected to derive queries from method names. The implementation may use an appropriate template/client or call an external source.

The contract must ensure:

- `fetch` returns at most `limit` elements, never a null container.
- Offset applies after tenant/status conditions and necessary dataset logic.
- Content has the exact order described by `sort`.
- `count` counts the same logical set, not just the current window.
- Data types, mapping, and limiting mechanisms match the store.
- No arbitrary filtering in the service after the source has selected the window.

In a real application, conditions may also include access permissions, time ranges, keywords, or soft-delete status. They must be applied consistently to both data and total.

## 8. Manually Creating Page and Slice from a Bounded Data Source

Illustrative service using `OrderReadPort` above. The example only accepts paged requests; it rejects unpaged requests to avoid accidentally loading all data from a large source.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;

public class CustomOrderPaging {

    private final OrderReadPort port;

    public CustomOrderPaging(OrderReadPort port) {
        this.port = Objects.requireNonNull(port, "port");
    }

    public Page<OrderRow> readPage(
        String tenantId,
        String status,
        Pageable pageable
    ) {
        requirePaged(pageable);

        int size = pageable.getPageSize();

        List<OrderRow> content = Objects.requireNonNull(
            port.fetch(
                tenantId,
                status,
                pageable.getOffset(),
                size,
                pageable.getSort()
            ),
            "fetch result"
        );

        if (content.size() > size) {
            throw new IllegalStateException(
                "Source returned more than the requested limit"
            );
        }

        long total = port.count(tenantId, status);

        if (total < 0) {
            throw new IllegalStateException(
                "Source returned a negative total"
            );
        }

        return new PageImpl<>(content, pageable, total);
    }

    public Slice<OrderRow> readSlice(
        String tenantId,
        String status,
        Pageable pageable
    ) {
        requirePaged(pageable);

        int size = pageable.getPageSize();
        int fetchLimit = Math.addExact(size, 1);

        List<OrderRow> fetched = Objects.requireNonNull(
            port.fetch(
                tenantId,
                status,
                pageable.getOffset(),
                fetchLimit,
                pageable.getSort()
            ),
            "fetch result"
        );

        if (fetched.size() > fetchLimit) {
            throw new IllegalStateException(
                "Source returned more than the requested limit"
            );
        }

        boolean hasNext = fetched.size() > size;

        List<OrderRow> content = new ArrayList<>(
            fetched.subList(0, Math.min(fetched.size(), size))
        );

        return new SliceImpl<>(content, pageable, hasNext);
    }

    private static void requirePaged(Pageable pageable) {
        Objects.requireNonNull(pageable, "pageable");

        if (pageable.isUnpaged()) {
            throw new IllegalArgumentException(
                "A paged request is required"
            );
        }
    }
}
```

Page size should be capped by API policy before calling the service. `Math.addExact` detects overflow if the read-ahead count can no longer be represented as an `int`.

The example does not implicitly open a transaction. If a consistent read boundary is needed, the application implementation must design it according to the store in use.

### 8.1. The Page Branch Needs the Total of the Same Dataset

`readPage` fetches a window and then fetches the total. Metadata is only accurate when both reads refer to the same logical set and the result satisfies consistency requirements.

If count omits tenant, status, or access permission conditions, total is wrong even when content is right.

If content is the result of deduplication or grouping, count must have the same element unit. Do not use physical row count as the total for a page containing distinct root objects.

### 8.2. The Slice Branch Uses a Lookahead Element

Suppose size equals 3 and the source returns:

```text
[7, 6, 5, 4]
```

The algorithm produces:

```text
content = [7, 6, 5]
hasNext = true
```

Element 4 is evidence that at least one element follows; it does not belong to the current slice content.

The next request still increments offset by size 3, not by the lookahead count 4. If incremented by `size + 1`, the lookahead element would be skipped.

If the source returns only 3 elements when requested at most 4 and the source completed the window per contract, there is no lookahead element; `hasNext` is false.

### 8.3. Why Not Just Check content.size() == size?

A page with exactly 20 elements can be:

- The final 20 elements of the entire set.
- The first 20 elements with more data still remaining.

The count 20 alone does not distinguish the two situations. Reading one extra element or using reliable continuation metadata from the source resolves that.

### 8.4. The Source Must Complete the Requested Window

The read-ahead algorithm assumes the source returns all available elements up to the limit and does not stop early while hiding remaining data.

If the source returns fewer than `limit` due to timeout, truncated transport, or another internal limit, do not treat that as a normally completed result to conclude there is no more data.

For remote APIs with a continuation token or dedicated flag, understand the source contract. "Fewer elements than size" is not a universal end-of-data rule across every protocol.

## 9. Total and Content Can Drift Due to Two Reads

Even when the data query and count use the same filters, data can change between the two reads:

```text
1. Fetch content.
2. Another process inserts/deletes data.
3. Count total.
4. Construct PageImpl.
```

In that case, the two values do not necessarily reflect the same point in time.

A read-only transaction does not automatically guarantee all reads share the same snapshot on every store and every isolation level. If the API needs stronger consistency, choose an appropriate mechanism from the data source.

`PageImpl`'s total adaptation mechanism does not replace transactions/snapshots and does not prove the result is strictly consistent.

### 9.1. When Total Is Only an Estimate

A search engine or external service may return an estimated total, a capped total, or a cached total. Do not expose that number in the API as an exact total without clarifying its semantics.

`Page` does not have a built-in generic flag expressing every kind of source precision. A dedicated response DTO with "estimated", "atLeast", or system-specific total policies may be needed.

If only loading more items is required, slice may fit better than trying to build a page with an unknown total.

## 10. PageableExecutionUtils Can Be Used When Conditions Fit

Spring Data Commons provides a utility to help build a page with a total supplier:

```java
import org.springframework.data.support.PageableExecutionUtils;

Page<OrderRow> page = PageableExecutionUtils.getPage(
    content,
    request,
    () -> port.count(tenantId, status)
);
```

The example assumes content was fetched for the exact window, does not exceed the requested size, and shares the same filters as count.

The utility can avoid invoking the supplier when element count and position allow deducing the total under the implementation's conditions. It does not necessarily call count in every case.

### 10.1. Conditions Before Deducing the Total

Do not apply this deduction to data that was arbitrarily trimmed after the query.

For example, the source returns 20 orders, then the service removes 8 orders using a condition not pushed down to the query. Content having 12 left does not mean this is the last page of the desired logical set.

Similarly, if a join/deduplicate mechanism causes the returned object count not to reflect the logical window as assumed, check carefully before relying on content-length deduction.

An empty page at a large offset also does not prove the total equals the offset. To preserve an accurate total in that case, counting may still be necessary.

### 10.2. The Utility Does Not Replace Fetching Data

`PageableExecutionUtils` does not execute the content query itself, does not apply filters, and does not create a snapshot. The supplier must also return a valid total per the contract.

Do not pass a list containing the slice's lookahead element into the utility and treat it as normal page content. Page content must be prepared with the right size and semantics beforehand.

## 11. Converting to DTOs: Use map When Element Count Is Unchanged

Suppose there is a DTO:

```java
public record OrderView(long id, BigDecimal total) {
}
```

You can convert:

```java
Page<OrderView> viewPage = page.map(
    row -> new OrderView(row.id(), row.total())
);

Slice<OrderView> viewSlice = slice.map(
    row -> new OrderView(row.id(), row.total())
);
```

`map` preserves pagination semantics and result metadata in a one-to-one transformation. There is no need to rebuild every field manually just to change the element type.

### 11.1. Filtering Is Not Mapping

If you remove some elements from content and reuse the old total/`hasNext`, review the contract:

- Does content still represent the right window of the filtered set?
- Does total still refer to the elements the caller is allowed to receive?
- Does it make the page short even though valid data remains ahead?
- Is the `hasNext` flag computed under the same logic?

If the filter is part of the result set definition, it should be applied before offset/limit and before count.

`map` also does not automatically fix metadata that was already wrong from the source. It preserves the result's existing contract without re-verifying the data source.

## 12. When Is Constructing Results Manually Appropriate?

### 12.1. Repository Fragment or Custom Template/Client

A complex query can be written in a custom implementation. The application fetches content and count, or content with lookahead, then returns a `Page`/`Slice` contract to the upper layer.

Manual wrapping does not grant the module extra query capabilities. SQL, CQL, Cypher, JSON, or actual search mechanisms must still be supported by the source.

### 12.2. Wrapping Responses from a Remote Service

A service returning items alongside an exact total can be converted into a page if concepts are compatible:

- Whether page index starts at 0 or 1.
- How offset and page size are interpreted.
- Whether items actually represent the window described by metadata.
- What ordering was applied.
- Whether total is exact, estimated, or capped.
- Whether the service alters page/size or caps results on its own.

For example, a 1-based source returns page 3, size 10. When fully compatible, the corresponding Commons description has page number 2.

Do not just change the number in the response while ignoring that the source fetched data under a different contract.

### 12.3. Sources Using Continuation Tokens

A continuation token is not automatically an offset or page number. If the client needs a token to proceed, `Pageable.next()` by page number cannot generate that token itself.

A response DTO holding the token or a scroll contract supported by the module may be needed. Only use `SliceImpl` when the application's continuation mechanism is fully captured; the `hasNext` flag does not carry the full continuation state of an arbitrary protocol.

### 12.4. Aggregating Multiple Sources

If two sources paginate independently, fetching "page 2" from each source, merging, and sorting does not automatically yield "page 2" of the combined set.

Global ordering, merge strategy, deduplication, and window position over the combined set must be determined. Totals can also only be summed straightforwardly when the sets meet appropriate conditions, such as being disjoint and sharing the same element unit.

`PageImpl` does not solve this distributed pagination problem. It only wraps a result after the application has solved it properly.

## 13. Separating the Internal Pagination Model from the JSON Contract

`PageImpl` and `SliceImpl` are useful in Java, but their entire internal serialization structure should not be treated as a public API schema controlled by the application.

You can create a response DTO with chosen fields. For example:

```java
import java.util.List;

import org.springframework.data.domain.Page;

public record PageResponse<T>(
    List<T> items,
    int page,
    int size,
    long totalElements,
    int totalPages,
    boolean hasNext
) {
    public static <T> PageResponse<T> from(Page<T> source) {
        return new PageResponse<>(
            source.getContent(),
            source.getNumber(),
            source.getSize(),
            source.getTotalElements(),
            source.getTotalPages(),
            source.hasNext()
        );
    }
}
```

The API should state clearly that the `page` field starts at 0 in this example. If the public interface uses a different numbering scheme, convert consistently at the boundary.

With a slice response, only expose metadata that is genuinely known, such as `items`, `size`, and `hasNext`. Do not add a fake `totalElements` to make the schema look like a page.

DTOs do not fix wrong content or metadata underneath. They simply make the data transfer contract explicit and chosen by the application.

## 14. Diagnosing Manually Constructed Results

| Symptom | Possible Cause | What to check |
|---|---|---|
| Page size is 20 but has 500 elements | Passed the entire list into the constructor | Was content sliced beforehand |
| Last page always reports more data | Used `content.size() == size` as sole evidence | Is there a lookahead element or source metadata |
| Slice has size + 1 elements | Forgot to drop the lookahead element | Trim before creating `SliceImpl` |
| Every step forward drops one element | Incremented offset by size + 1 | Step size must follow logical size |
| Total equals page element count | Confused total with content length | Total of the entire filtered set |
| Total differs from passed argument | Constructor adapted total in matching scenario | Offset, element count, and `PageImpl` rules |
| Empty page makes total 0 despite data in set | Misused `Page.empty` | Is this an empty set or an out-of-range page |
| Metadata shows sort yet content is out of order | Only attached Sort to the wrapper | Did the source or prior step actually sort |
| Content is right yet total leaks other tenants | Count missing scope conditions | Filters and permissions for both queries |
| Unusually short page despite plenty of data | Filtered/deduplicated after fetching window | Order of processing steps |
| Reads diverge when data changes | Content and count not from same snapshot | Source consistency level and transactions |

### 14.1. Invariants to Maintain in Normal Paged Cases

- Content is non-null.
- Page number is non-negative, page size is positive for valid requests.
- Content does not exceed the logical page/slice size.
- Total is non-negative and counts the right element type.
- `Pageable` describes the window and ordering actually used.
- Continuation flag has evidence from the source or a valid algorithm.
- Filters and access scope are consistent before data limiting.

Do not treat successful object construction as confirmation that all invariants hold.

### 14.2. Expected Data for Verification

With snapshot `[10, 20, 30, 40, 50, 60, 70, 80]`:

| Request | Expected Content | Total | Has next |
|---|---|---:|---|
| Page 0, size 3 | `[10, 20, 30]` | 8 | true |
| Page 2, size 3 | `[70, 80]` | 8 | false |
| Page 4, size 3 | `[]` | 8 | false |
| Unpaged | Entire snapshot | 8 | false |

With slice of size 3, source completes window fetching up to 4:

| Elements returned by source | Content elements | Has next |
|---:|---:|---|
| 0 | 0 | false |
| 2 | 2 | false |
| 3 | 3 | false |
| 4 | 3 | true |

These are expectations to verify in real projects. Add cases for filters, sort, tenant, data changes, and the source mechanism in use.

## 15. Practice Exercises

### Exercise 1: Does the Constructor Paginate?

A list with 100 elements is passed in:

```java
new PageImpl<>(allRows, PageRequest.of(1, 10), 100);
```

Does it automatically extract elements 11 through 20?

**Solution Hint:** No. Content remains the list passed in. Fetch the right window from the source or slice the snapshot yourself before wrapping.

### Exercise 2: If Length Equals Size, Is There a Next Page?

The source returns exactly 20 elements when only 20 were requested. Can we claim `hasNext = true`?

**Solution Hint:** No. Those might be the very last 20 elements. Read one extra element or use reliable continuation information from the source.

### Exercise 3: Fixing the Skipped Lookahead Element Bug

An application fetches 21 elements for a slice of size 20, returns the first 20 elements, and then increments offset by 21.

**Solution Hint:** The next offset must increment by the 20 logical elements returned. The 21st element was the lookahead element and must still have a chance to appear in the next fetch.

### Exercise 4: Adjusted Total

A request has offset 20, size 10; content has 5 elements; input total is 23. Why might `getTotalElements()` be 25?

**Solution Hint:** `PageImpl` has a mechanism that adapts the total based on content in corresponding end-of-page scenarios. It does not recount the database, so still investigate why content and initial total diverged.

### Exercise 5: Empty Page and Non-Zero Total

The entire set has 8 elements, and the caller requests page 4 with size 3. Should `Page.empty(request)` always be used?

**Solution Hint:** Not if the API needs to preserve total 8. You can construct `PageImpl` with empty content, the current request, and the known total. An out-of-range page differs from an entirely empty set.

### Exercise 6: Filtering After Fetching a Page

The source returns 20 orders and the service removes 7 orders lacking permissions. Count still counts all orders. Can the old metadata be kept?

**Solution Hint:** It fails the permission-scoped result set contract. Permission conditions must be applied before the window and in the total source, or another data retrieval design must ensure consistent semantics.

### Exercise 7: Converting to DTO

You want to transform each `OrderRow` into an `OrderView`, preserving element count, request, and metadata. Do you need to rebuild `PageImpl` manually?

**Solution Hint:** Usually you can use `page.map(...)` or `slice.map(...)`. Filtering out elements is a different situation that requires reviewing the dataset and metadata.

## 16. Things to Remember

- `PageImpl` and `SliceImpl` wrap already-prepared content; they do not query or slice pages themselves.
- Page needs a total over the same logical set; slice needs evidence of a following slice.
- `getSize()` is the requested size, `getNumberOfElements()` is the actual element count.
- With in-memory snapshots, check offset as `long` before converting to a list index.
- With lookahead slices, return at most `size` elements and advance the step by `size`.
- `PageImpl` may adapt total, but does not fix every inconsistency or create a source snapshot.
- Keep filters, sort, count unit, and access scope consistent before offset/limit.
- Use `map` for one-to-one conversions; choose a dedicated API DTO when exposing an explicit metadata contract.
