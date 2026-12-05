# Distinguishing Total Elements, Page Size, and Page Count

When paginating in Spring Data, three numbers are frequently confused: **total elements**, **page size**, and **total pages**. They answer three different questions:

- **Total elements** tells you how many records match the query criteria.
- **Page size** tells you the maximum number of records requested per page.
- **Total pages** tells you how many pages are needed to hold all results at the selected page size.

Spring Data represents a pagination request using `Pageable` and the result using `Page<T>`. A repository can accept `Pageable` to read a slice of data and return a `Page` containing the current content along with metadata about the result set.

## Objectives

After this lesson, you will be able to:

- Distinguish `totalElements`, `pageSize`, `totalPages`, and the actual element count on a page.
- Calculate total pages from total elements and page size.
- Create pagination requests using `PageRequest`.
- Read metadata from `Page<T>`.
- Combine sorting with pagination for stable result ordering.
- Recognize the impact of the last page, empty pages, and changing data.
- Understand pagination cost when using MapKeyValueAdapter.

## 1. Four Numbers to Distinguish

Suppose a query finds **47 products** and the application requests at most **10 products** per page.

| Concept | Example Value | Meaning |
|---|---:|---|
| Total elements (`totalElements`) | 47 | Total number of products matching the criteria |
| Page size (`pageSize`) | 10 | Maximum number of products requested per page |
| Total pages (`totalPages`) | 5 | Number of pages needed to display all 47 products |
| Current page elements (`numberOfElements`) | 10 or 7 | Actual number of products returned on the viewed page |

Page size is a requested limit, not a guarantee of how many elements appear on every page. The first four pages in the example can have 10 products; the last page only has 7 left.

### Formula for Total Pages

With a page size greater than 0:

\[
\text{totalPages} =
\left\lceil
\frac{\text{totalElements}}{\text{pageSize}}
\right\rceil
\]

Example:

\[
\left\lceil \frac{47}{10} \right\rceil = 5
\]

If total elements divide evenly by page size, no remainder page is needed:

\[
\left\lceil \frac{50}{10} \right\rceil = 5
\]

If there are no matching elements, total pages is 0:

\[
\left\lceil \frac{0}{10} \right\rceil = 0
\]

In applications, let Spring Data provide `getTotalPages()` rather than recomputing it manually once you already have a Page object.

## 2. PageRequest and Pageable

`Pageable` describes a request to read a page. `PageRequest` is a common implementation for creating that request.

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable pageable = PageRequest.of(0, 10);
~~~

The two parameters are respectively:

1. Page index: page position, starting from **0**.
2. Page size: maximum number of elements requested in the page.

Therefore:

- `PageRequest.of(0, 10)`: first page, up to 10 elements.
- `PageRequest.of(1, 10)`: second page, up to 10 elements.
- `PageRequest.of(2, 10)`: third page, up to 10 elements.

Page indexes start at 0, whereas page numbers shown to users typically start at 1. If an API receives `page=1` to mean the first page, the controller must convert it to index 0 before creating a PageRequest.

### Offset of a Page

With offset-based pagination, the starting position is calculated by:

\[
\text{offset} = \text{pageNumber} \times \text{pageSize}
\]

For example, `PageRequest.of(2, 10)` has an offset of 20, meaning it requests starting from the 21st element in the result order (when counting positions from 1).

Do not pass an offset as a page index. PageRequest takes the page number and then provides the corresponding offset via `getOffset()`.

## 3. Reading Metadata from Page

A repository can return `Page<Product>`:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends PagingAndSortingRepository<Product, String> {
}

Pageable pageable = PageRequest.of(0, 10);
Page<Product> page = products.findAll(pageable);
~~~

Key metadata methods:

| Method | Return Type | Meaning |
|---|---|---|
| `getTotalElements()` | `long` | Total number of elements matching the query |
| `getSize()` | `int` | Requested page size |
| `getTotalPages()` | `int` | Total number of pages |
| `getNumber()` | `int` | Current page index, starting from 0 |
| `getNumberOfElements()` | `int` | Actual number of elements on the current page |
| `getContent()` | `List<T>` | Content of the current page |
| `getOffset()` | `long` | Offset of the current page |
| `hasNext()` | `boolean` | Whether a next page exists |
| `hasPrevious()` | `boolean` | Whether a previous page exists |
| `isFirst()` | `boolean` | Whether this is the first page |
| `isLast()` | `boolean` | Whether this is the last page |

Example reading the values:

~~~java
long totalElements = page.getTotalElements();
int pageSize = page.getSize();
int totalPages = page.getTotalPages();
int currentPage = page.getNumber();
int currentElementCount = page.getNumberOfElements();

List<Product> content = page.getContent();
~~~

Do not confuse `getSize()` with `getNumberOfElements()`. A last page can have a requested size of 10 while containing only 7 elements.

## 4. Illustrating 47 Elements with Page Size 10

Suppose after filtering and sorting there are 47 products. When divided into pages of size 10:

Each row below represents a page. The last page only has 7 elements left.

| Page | Page index | Element positions | Actual elements |
|---:|---:|---:|---:|
| 1 | 0 | 1–10 | 10 |
| 2 | 1 | 11–20 | 10 |
| 3 | 2 | 21–30 | 10 |
| 4 | 3 | 31–40 | 10 |
| 5 | 4 | 41–47 | 7 |

In total: **47 elements**, **5 pages**, requested page size is **10**.

On the last page:

- `getSize()` returns 10.
- `getNumberOfElements()` returns 7.
- `getTotalElements()` returns 47.
- `getTotalPages()` returns 5.
- `isLast()` returns true.

This is an important example for understanding that page size is a requested upper bound, while actual element count depends on remaining data.

## 5. Calculating Results in Various Cases

| Total elements | Page size | Total pages | Last page elements |
|---:|---:|---:|---:|
| 0 | 10 | 0 | 0 |
| 7 | 10 | 1 | 7 |
| 10 | 10 | 1 | 10 |
| 11 | 10 | 2 | 1 |
| 20 | 10 | 2 | 10 |
| 21 | 10 | 3 | 1 |
| 47 | 10 | 5 | 7 |
| 100 | 25 | 4 | 25 |

Formula for last page element count when total elements is greater than 0:

\[
\text{lastPageElements} =
\text{totalElements}
-
(\text{totalPages}-1)\times\text{pageSize}
\]

Example with 47 elements and page size 10:

\[
47 - (5-1)\times 10 = 7
\]

If total elements divide evenly by page size, the last page has the full requested count of elements.

## 6. Combining Sort with Pageable

Pagination generally needs an explicit order so elements do not arbitrarily shift positions across reads. You can pass Sort when creating PageRequest:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("name"),
    Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 10, sort);

Page<Product> page = products.findAll(pageable);
~~~

This example sorts by name ascending, then by ID ascending.

### Why Include a Secondary Criterion?

If multiple products share the same name, sorting only by `name` can produce an undefined order among equal products. When moving to the next page, data can be duplicated or skipped if order changes between queries.

Adding a unique secondary criterion like ID produces a more deterministic order:

~~~java
Sort sort = Sort.by(
    Sort.Order.asc("name"),
    Sort.Order.asc("id")
);
~~~

The ID must be present and unique within the queried data scope. This sorting approach makes offset pagination more stable when data does not change.

### Processing Order

Logically, a paginated query generally consists of these steps:

1. Apply filter criteria to determine the matching element set.
2. Sort the result set according to Sort.
3. Select the data slice corresponding to page index and page size.
4. Build the Page containing content and metadata.

Sort does not alter the total number of matching elements; it only changes order. Page size determines how much content is retrieved each time.

## 7. Paginating Conditional Queries

If a repository has a method finding by status, you can add a Pageable parameter and return Page:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    Page<Product> findByStatus(String status, Pageable pageable);
}
~~~

Usage:

~~~java
Pageable pageable = PageRequest.of(
    0,
    10,
    Sort.by(Sort.Order.asc("name"), Sort.Order.asc("id"))
);

Page<Product> activeProducts =
    products.findByStatus("ACTIVE", pageable);
~~~

In this example, `totalElements` is the total number of products with status ACTIVE, not the total number of products across all statuses. Filtering is applied before pagination.

If there are 47 products in stock but only 23 are ACTIVE, with page size 10 then:

\[
\text{totalPages} = \left\lceil \frac{23}{10} \right\rceil = 3
\]

Page metadata describes the query's result set after filtering.

## 8. Empty Pages and Out-of-Range Page Indexes

There are two distinct cases to handle.

**No matching records:** the query has a total element count of 0. Page content is empty, `totalElements` is 0, and `totalPages` is 0.

**Out-of-range page index:** data may exist, yet the caller requests a page outside the current range. For example, with 47 elements and page size 10, valid indexes are 0 through 4; requesting index 5 yields no content.

In the second case, distinguish an empty page from an empty datastore. If the Page implementation provides total element metadata, `totalElements` still indicates there are 47 matching results.

~~~java
Pageable pageable = PageRequest.of(5, 10);
Page<Product> page = products.findAll(pageable);

if (page.isEmpty()) {
    // Current page has no elements.
}

long total = page.getTotalElements();
~~~

Do not automatically treat an empty page as a 404 error if the API wants to allow clients to request a page that has no data yet. Response rules depend on the API contract.

## 9. Data Changing Between Page Reads

Pagination by page index and offset can shift when data changes.

For example:

1. The client reads the first page with 10 elements.
2. A new product is inserted at the start of the sorted list.
3. The client requests the next page.
4. An element that appeared on the first page may repeat on the second page, or an element may be pushed to another position.

Adding a secondary sort by ID stabilizes order when data is unchanged, but cannot prevent offset shifts when inserts or deletes happen between reads.

For frequently changing data, consider:

- Accepting eventual consistency across pages and designing the UI accordingly.
- Limiting the time window between page requests.
- Using cursor/keyset pagination if supported by the adapter and API.
- Using snapshots or consistent-read transactions if provided by the datastore.

Do not assume every KeyValue repository supports cursor pagination. Check the API and capabilities of the specific adapter.

## 10. Performance Limits with MapKeyValueAdapter

MapKeyValueAdapter holds data in process memory. A repository may expose a `Pageable` API, yet that does not guarantee the adapter reads only the exact elements of the requested page.

To compute a Page, the implementation may need to:

- Scan entities in the keyspace to identify matching elements.
- Count the total number of matching elements.
- Sort results as requested.
- Select elements according to offset and page size.

Therefore, a page size of 10 does not mean only 10 objects are processed. For large datasets, the cost of filtering, counting, and sorting can still grow with dataset size.

In a database with proper indexes, the system can leverage indexes to filter and sort more efficiently. With the Map adapter, treat pagination as an API practice and verify performance at realistic data scales.

## 11. Example Service Returning Pagination Metadata

A service can return Page directly to the caller layer:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {

    private final ProductRepository products;

    public ProductQueryService(ProductRepository products) {
        this.products = products;
    }

    public Page<Product> findPage(int pageNumber, int pageSize) {
        if (pageNumber < 0) {
            throw new IllegalArgumentException("Page index must be >= 0");
        }

        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                "Page size must be between 1 and 100"
            );
        }

        Pageable pageable = PageRequest.of(
            pageNumber,
            pageSize,
            Sort.by(
                Sort.Order.asc("name"),
                Sort.Order.asc("id")
            )
        );

        return products.findAll(pageable);
    }
}
~~~

The API layer can map Page into a DTO containing content and metadata:

~~~java
public record PageResponse<T>(
    List<T> content,
    long totalElements,
    int pageSize,
    int totalPages,
    int pageNumber,
    int numberOfElements,
    boolean hasNext
) {
}
~~~

Mapping:

~~~java
PageResponse<Product> response = new PageResponse<>(
    page.getContent(),
    page.getTotalElements(),
    page.getSize(),
    page.getTotalPages(),
    page.getNumber(),
    page.getNumberOfElements(),
    page.hasNext()
);
~~~

This DTO lets clients know total results, page size, current position, and whether a next page can be requested.

## 12. Self-Check

1. How do `getTotalElements()` and `getNumberOfElements()` differ?
2. If there are 47 elements and the page size is 10, what is the total number of pages?
3. Why can the last page have 7 elements even though `getSize()` returns 10?
4. Does PageRequest start page numbering from 0 or 1?
5. Does Sort change `totalElements`?
6. Why does adding ID as a secondary sort criterion make pagination more stable?
7. How does an empty page due to zero results differ from an empty page due to an out-of-range page index?
8. Why might MapKeyValueAdapter have to process many entities even when page size is small?

**Answer Hints:** totalElements is the total query result count while numberOfElements is the element count on the current page; 47/10 requires 5 pages; the last page has 7 elements remaining; page index starts at 0; sort only changes order; a unique ID creates a more deterministic order; totalElements distinguishes an empty store from an out-of-range page; the adapter may have to filter, count, and sort the whole set in memory.

## Conclusion

`totalElements` is the total number of matching records, `pageSize` is the maximum number of records requested per page, and `totalPages` is the number of pages required to hold all results. `numberOfElements` reports the actual number of elements on the current page, which is especially useful when reading the last page. Use Page and Pageable instead of computing metadata manually, index pages starting from 0, sort by deterministic criteria, and evaluate filtering, counting, and sorting costs against the actual adapter.
