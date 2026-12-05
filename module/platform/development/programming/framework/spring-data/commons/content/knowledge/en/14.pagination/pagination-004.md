# totalElements, totalPages, hasNext, and Navigation Information

## Lesson Objectives

A page of results does not just contain a list of elements. The screen also needs to know the total number of results, total pages, current position, and whether navigating to a previous or next page is possible. In Spring Data Commons, `Page<T>` provides this information through a common contract.

After this lesson, you will be able to:

- Distinguish the total number of elements from the number of elements on the current page.
- Read `totalPages` accurately when page indexing starts at 0.
- Use `hasNext`, `hasPrevious`, `isFirst`, and `isLast` according to their actual semantics.
- Build navigation requests without accidentally dropping pagination on the last page.
- Recognize the limits of counting and consistency when data changes.
- Construct response metadata for an API following an explicit convention.

The examples use synchronous repositories with a store that supports pagination. Commons defines the abstraction, while the storage module decides how data is fetched, totals are computed, and limits are applied on the backend.

## 1. Distinguishing the Request from Result Metadata

```text
Pageable: which page, what size, what order do I want?
                    ↓
Repository and store execute the query
                    ↓
Page<T>: here is the data and metadata for this read
```

`Pageable` does not know the total data count. Calling `pageable.next()` only creates a request with the next page index; it does not confirm that page exists.

`Page<T>` combines content with total and navigation information. The metadata getters on an already-received `Page` object are not commands that trigger a new query each time they are called.

Repository example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

interface ProductRepository extends Repository<Product, Long> {

    Page<Product> findByTenantIdAndActiveTrue(
            String tenantId, Pageable pageable);
}
```

Suppose `Product` has properties `id`, `tenantId`, `name`, `active`, `createdAt`, already mapped for the store. The query fetches active products within a tenant.

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

PageRequest request = PageRequest.of(
        0,
        20,
        Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")
        )
);

Page<Product> page = repository.findByTenantIdAndActiveTrue(
        tenantId, request);
```

The first page has index `0`. The total values on `page` must be understood within the exact tenant scope and active filter of this query.

## 2. Quantities That Are Commonly Confused

| API | Return Type | Meaning |
| --- | --- | --- |
| `getNumber()` | `int` | Current page index, starting from 0 |
| `getSize()` | `int` | Page size per the request contract |
| `getNumberOfElements()` | `int` | Actual number of elements in the page content |
| `getTotalElements()` | `long` | Total number of matching elements per Page metadata |
| `getTotalPages()` | `int` | Total number of pages derived from page size and total count |
| `hasContent()` | `boolean` | Whether the current page has any elements |

With a normally paged `Page`, `getSize()` does not shrink just because the last page has fewer elements. `getNumberOfElements()` describes the actual number of elements on that page.

Example with a total of 53 and page size of 20:

| Page index | Actual content | size | totalElements | totalPages |
| --- | --- | --- | --- | --- |
| 0 | 20 elements | 20 | 53 | 3 |
| 1 | 20 elements | 20 | 53 | 3 |
| 2 | 13 elements | 20 | 53 | 3 |

`totalElements` is not the number of elements on the current page. Nor is it the total of all products across the entire system if the query only examines a single tenant and a single status.

If you only need the number of elements currently displayed, use `getNumberOfElements()` or the content size. You do not need the overall total to answer that question.

## 3. Understanding totalPages and the Last Page Index

For a paged request with size `S > 0` and total `N >= 0`, the standard meaning is:

```text
 totalPages = ceiling of N / S
```

Examples:

| N | S | totalPages | Indices with data |
| --- | --- | --- | --- |
| 0 | 20 | 0 | No pages contain data |
| 1 | 20 | 1 | 0 |
| 20 | 20 | 1 | 0 |
| 21 | 20 | 2 | 0, 1 |
| 40 | 20 | 2 | 0, 1 |
| 53 | 20 | 3 | 0, 1, 2 |

When `totalPages > 0`, the index of the last page with data is:

```text
 lastPageIndex = totalPages - 1
```

Do not use `PageRequest.of(page.getTotalPages(), size)` to request the last page. With 3 pages, that call creates a request for index 3, which is the fourth page from a user's counting perspective.

When the total number of pages is 0, do not compute index `-1` and construct a `PageRequest` from it. A page 0 request returning empty content is a state that must be handled separately in the UI.

The formulas above describe paged requests with a positive size. Do not apply them mechanically to an unpaged representation or divide by zero for another result structure.

## 4. hasNext Must Not Be Inferred Solely from a Full Page

`hasNext()` answers: according to this result's navigation metadata, is there a next page?

For a normally paged `Page` with index `p` and total pages `P`, the corresponding meaning is:

```text
 hasNext = p + 1 < P
```

Compare two reads with page size 20:

| Total elements | Current page | Elements in page | hasNext |
| --- | --- | --- | --- |
| 40 | 1 | 20 | false |
| 41 | 1 | 20 | true |
| 53 | 1 | 20 | true |
| 53 | 2 | 13 | false |

A page with exactly 20 elements can still be the last page if the total ends right at that boundary. Therefore:

```java
boolean hasNext = page.getContent().size() == page.getSize();
```

is not a valid replacement for `page.hasNext()`.

A full list only indicates that the query returned the requested number of items. It does not indicate whether more data follows behind it.

### Comparison with Slice

`Slice<T>` also provides `hasNext`, but does not require total elements/pages like `Page`. The module can fetch one extra element or use an equivalent mechanism to determine whether more data follows.

If the UI only needs a "Next" button, `Slice` can satisfy it without requiring a total count. Do not take a `Slice` and set `totalElements` to the slice's element count to simulate `Page` metadata.

## 5. hasPrevious, isFirst, and isLast

| API | How to interpret |
| --- | --- |
| `hasPrevious()` | There is a previous page position based on the current index |
| `isFirst()` | Currently at the first position per the navigation contract |
| `hasNext()` | There is a next page per the result metadata |
| `isLast()` | There is no next page per the navigation contract |

With total 53 and size 20:

| pageIndex | hasPrevious | isFirst | hasNext | isLast |
| --- | --- | --- | --- | --- |
| 0 | false | true | true | false |
| 1 | true | false | true | false |
| 2 | true | false | false | true |

### 5.1. isLast Is Not a Check That the Index Is Always Valid

An out-of-bounds request can return an empty `Page`. For example, index 3 with 3 total pages is already past the last page containing data.

Under standard `PageImpl` navigation behavior, that result may have:

```text
number = 3
numberOfElements = 0
totalElements = 53
totalPages = 3
hasNext = false
isLast = true
```

`isLast = true` here indicates there is no following page according to the metadata; it does not confirm that index 3 itself is a valid last page containing data.

If the application needs to confirm the index is within the known range, it must explicitly check that total pages is positive and the index is less than total pages. When data changes concurrently, that range still reflects only the corresponding read.

### 5.2. hasPrevious Does Not Run a Probe Query

An empty `Page` at an index greater than 0 can still report `hasPrevious = true`. This describes the prior position and does not guarantee that the previous page currently still has content after insertions or deletions.

If the request is far beyond the end, stepping back one page may still be out of bounds. The application needs to define a navigation policy rather than treating `hasPrevious` as a command that automatically locates the nearest non-empty page.

## 6. Safe Navigation Using Result Metadata

```java
if (page.hasNext()) {
    Pageable nextRequest = page.nextPageable();

    Page<Product> nextPage =
            repository.findByTenantIdAndActiveTrue(
                    tenantId, nextRequest);

    // Use nextPage according to the application flow.
}
```

Similarly:

```java
if (page.hasPrevious()) {
    Pageable previousRequest = page.previousPageable();

    Page<Product> previousPage =
            repository.findByTenantIdAndActiveTrue(
                    tenantId, previousRequest);

    // Use previousPage according to the application flow.
}
```

Navigation `Pageable` factory methods preserve the necessary information per the result's contract. Tenant criteria and filters still need to be passed consistently to the next repository call.

### Be Careful with Unpaged Representations at Boundaries

When there is no next or previous page, `nextPageable()` or `previousPageable()` can return `Pageable.unpaged()` per the API contract.

Therefore, do not do the following without checking:

```java
// Has not checked whether there is a next page.
Page<Product> next = repository.findByTenantIdAndActiveTrue(
        tenantId, page.nextPageable());
```

On the last page, an unpaged representation can cause the subsequent call to stop limiting the page as intended, if the store accepts it. Always use `hasNext()` or `hasPrevious()` before performing navigation.

### Creating the Next Position Differs from Confirming Data Exists

```java
Pageable blindlyNext = request.next();
```

This call only increments the requested position. It does not use `Page` metadata and does not confirm remaining data. Your choice of API must match the intent: constructing a new position, or only proceeding when the result reports a next page.

## 7. An Empty Page Does Not Always Mean the Entire Query Has No Data

Two results can both have `hasContent() = false`:

| Case | Page content | Total per metadata |
| --- | --- | --- |
| Filter matches no products | Empty | 0 |
| Page index exceeds available data | Empty | Can be greater than 0 |

The UI should distinguish the messages:

```text
No products match the filter
```

and:

```text
The requested page currently has no data
```

When the user changes filters, resetting the index to the first page usually helps avoid staying on a page too far into the new result set. That is a UI policy that should be implemented intentionally.

Policies for out-of-bounds pages may be returning an empty page, reporting a range error, or redirecting to an appropriate position. The API contract should be consistent; the repository has no obligation to silently replace the request with the last page.

With a completely empty set at the first position, `isFirst` and `isLast` can both be true. There is no need to create a dummy element just to make these two states differ.

## 8. The Total Must Be Computed over the Exact Result Set

`totalElements` is meaningful when the count describes the exact same scope as the page content.

If the page data filters by tenant and active status, while the count only filters by active status, the UI can display an incorrect total and expose data volume outside the tenant scope.

With derived queries, the module usually builds both the read and count from the same conditions. With declared queries, the author may need to provide a matching count query.

### Spring Data JPA-Specific Example

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

interface JpaProductRepository extends Repository<Product, Long> {

    @Query(
        value = """
            select p from Product p
            where p.tenantId = :tenantId
              and p.active = true
            """,
        countQuery = """
            select count(p) from Product p
            where p.tenantId = :tenantId
              and p.active = true
            """
    )
    Page<Product> findActiveProducts(
            @Param("tenantId") String tenantId,
            Pageable pageable);
}
```

This is JPQL and a JPA annotation, assuming an entity named `Product` with corresponding mapping. Do not carry this exact syntax over to MongoDB or treat `countQuery` as an identical feature across every store.

Conditions and bindings must match between the two queries. You do not need to declare a manual count query for every simple query; the example clarifies responsibility when you explicitly supply one.

### Joins, Distinct, and Logical Totals

A join can create multiple physical rows for the same entity. If the content returns distinct entities while the count query counts all joined rows, the total can be inflated.

Count the exact result unit: entity, projection, aggregated group, or business unit that the page represents. `count(distinct ...)` can be part of the solution in suitable cases, but is not a universal fix for every query.

## 9. Count Cost and Consistency Limits

A `Page` usually needs to fetch content and determine the total count. The module may run an additional count query or optimize when the total can already be deduced in qualifying situations.

Therefore, do not assume:

- Calling `getTotalElements()` runs a count every time it is called.
- Every `Page` retrieval always executes exactly two queries.
- The count query and data query always observe the same snapshot.

These conclusions depend on specific execution behavior and configuration.

### 9.1. The Total Is Information for That Read, Not a Guarantee Across Requests

Suppose the first read reports 53 elements. Before the user clicks the last page, products may be added or deleted. The next read may report a different total or return an empty page.

Transactions and isolation levels affect consistency across read operations. Simply adding a normal transaction or setting `readOnly = true` is not enough to conclude every backend will provide the same snapshot in all situations.

Nor does an initial `Page` hold a snapshot across multiple HTTP requests.

### 9.2. When Total Is Not Needed, Do Not Invent a Substitute Number

If the requirement only needs forward scrolling, consider `Slice` or a scroll/cursor mechanism supported by the store. If the total is only an application-supplied estimate, the API must state clearly that it is an estimate rather than giving it the semantics of an exact count.

Count expense should be observed against actual filters, indexes, and data. A data query returning few elements does not mean the corresponding count query is cheap.

## 10. Manually Constructing PageImpl Does Not Count the Database

For adapters or pre-fetched results, you may need `PageImpl`. The constructor takes content, a `Pageable`, and a total that you provide; it does not call the repository to count the entire dataset.

Contract-breaking example:

```java
// Do not use items.size() as the overall total when items is only one page.
Page<Product> page = new PageImpl<>(items, pageable, items.size());
```

If `items` only holds 20 elements out of 53 total, that size is not the overall total.

`PageImpl` may adjust the supplied total in certain cases based on offset and content to reduce certain inconsistencies near the end. That adjustment mechanism does not turn an unsubstantiated total into an accurate full-database count.

Therefore, when building an adapter:

1. Determine whether the content has already been paginated.
2. Determine the total count source using the exact same criteria.
3. Pass metadata that shares the same semantics as the content.
4. Do not paginate a second time over content that is already a single page.

The `Page` examples in this lesson assume a paged request with a positive size. For unpaged, do not apply index/last-page formulas mechanically; define a separate representation contract if the API allows that state.

## 11. Mapping to DTOs While Preserving Metadata

If you only change the shape of each element, you can use `Page.map(...)`:

```java
Page<ProductView> views = page.map(ProductView::from);
```

Example view using a Java record in a project with an appropriate language level:

```java
record ProductView(Long id, String name) {

    static ProductView from(Product product) {
        return new ProductView(product.getId(), product.getName());
    }
}
```

The `map` operation converts the content to `ProductView` and preserves `Page` pagination metadata per contract. It does not automatically re-run a count query.

If you only do:

```java
List<ProductView> items = page.getContent().stream()
        .map(ProductView::from)
        .collect(Collectors.toList());
```

then `items` is only a list. To return totals and navigation information, you still need to retain the `Page` or map metadata separately. This example requires importing `List` and `Collectors`.

### Example Envelope for a 0-Based API

```java
import java.util.List;

import org.springframework.data.domain.Page;

record PageEnvelope<T>(
        List<T> items,
        int pageIndex,
        int pageSize,
        int numberOfElements,
        long totalElements,
        int totalPages,
        boolean hasNext,
        boolean hasPrevious,
        Integer nextPageIndex,
        Integer previousPageIndex) {

    static <T> PageEnvelope<T> from(Page<T> page) {
        if (page.getPageable().isUnpaged()) {
            throw new IllegalArgumentException(
                    "This envelope requires a paged result");
        }

        return new PageEnvelope<>(
                page.getContent(),
                page.getNumber(),
                page.getSize(),
                page.getNumberOfElements(),
                page.getTotalElements(),
                page.getTotalPages(),
                page.hasNext(),
                page.hasPrevious(),
                page.hasNext() ? page.getNumber() + 1 : null,
                page.hasPrevious() ? page.getNumber() - 1 : null
        );
    }
}
```

In the illustrative schema, the two navigation index fields are allowed to be null when no corresponding direction exists. They are API representation choices, not general Spring Data requirements.

Indices in the envelope start at 0. If the external API uses 1-based page numbers, convert consistently at the boundary and name fields clearly; `totalPages` is a count, so do not add 1 to it.

This envelope does not solve the out-of-bounds page policy by itself. For instance, `previousPageIndex` is still just the immediately preceding index, not a rediscovered valid last page.

## 12. Displaying the Element Range Without Producing False Information

For a paged `Page` that has content:

```text
 first displayed position = offset + 1
 last displayed position = offset + numberOfElements
```

Example for page index 2, size 20, with 13 elements:

```text
Showing 41–53 of 53 products
```

You can obtain offset from `page.getPageable().getOffset()` in the paged branch. Use `long` for appropriate position arithmetic.

Only display this range when `page.hasContent()` is true. For an empty out-of-bounds page, do not produce a range like "61–60" or claim the overall total is 0 just because there is no content at the requested position.

Similarly, only display a label like "Page 3/3" after converting the internal index to the proper display number and when handling an appropriate position. A page requested beyond the end needs its own state rather than a confusing "Page 4/3" label.

Useful data cases for verifying metadata:

| Case | What to observe |
| --- | --- |
| Total equals 0 | Empty content, UI state does not compute a negative last page |
| Total less than size | Single page with content, fewer elements than size |
| Total exactly equals size | Full page and no following page |
| Total is a multiple of size | Last page is still full, yet hasNext is false |
| Total exceeds a multiple by one | Additional last page with only one element |
| Out-of-bounds request | Distinguish an empty page from an empty entire set |
| Data changes between reads | Total and content may change depending on consistency level |
| Count query missing a filter | Wrong metadata even though page content looks valid |

## 13. Self-Check Exercises

### Exercise 1: Full Page

There are 40 results, size 20, currently at `pageIndex` 1. The current page has 20 elements. What should `hasNext()` be?

**Answer Hint:** False. This is the last page even though the page is full. The number of elements on a page alone does not prove a next page exists.

### Exercise 2: Last Page and Index

`Page` reports `totalPages = 5`. When data exists, what is the last page index under the internal convention?

**Answer Hint:** 4. Total pages is a count, not a 0-based index.

### Exercise 3: Empty Content with Positive Total

A `Page` has empty content and `totalElements` equal to 53. Can we conclude the filter matches no products?

**Answer Hint:** No. The request may be out of bounds or there may be inconsistency from changing data. Check the index, total pages, and execution conditions.

### Exercise 4: Navigation at Boundaries

Should you always call the repository with `page.nextPageable()` without checking `hasNext()`?

**Answer Hint:** No. When there is no next page, the API can return an unpaged representation. Check metadata before making the navigation call.

### Exercise 5: Self-Supplied Total

An adapter only has 20 elements of one page and passes `items.size()` as total to `PageImpl`. Is that enough to produce accurate overall metadata?

**Answer Hint:** No. A total count source matching the same criteria is required. `PageImpl` does not count the database itself, and adjusting certain cases does not replace that count.

### Exercise 6: Total Not Needed

A screen only has a "Next" button and does not display totals. Is it mandatory to use `Page` with a count query?

**Answer Hint:** No. You can consider `Slice` or another mechanism supported by the store. Do not fabricate a dummy total just to keep an unnecessary response shape.

## Key Takeaways

- `totalElements` is the total matching the query criteria; `numberOfElements` is the actual number of elements on the page.
- `totalPages` is the number of pages; the last page index with data is `totalPages` minus 1 when total pages is positive.
- Use `hasNext` and `hasPrevious` for navigation; a full page, `isLast`, or empty content alone does not answer every question about range.
- Content and count must share the same semantics; metadata does not automatically create a snapshot across requests.
- Preserve metadata when mapping DTOs, and clearly define index conventions, empty pages, and out-of-bounds pages in the API contract.
