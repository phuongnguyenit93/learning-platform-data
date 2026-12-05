# Creating PageRequest and Reading Page via Repository

Pagination lets an application retrieve only a subset of results per query instead of returning the entire dataset. In Spring Data, `PageRequest` is a way to create a `Pageable` object describing page number, page size, and sort order; `Page<T>` represents the page content along with metadata such as total elements and total pages.

In `SPRING_DATA_KEY_VALUE`, a Repository accepts `Pageable` to pass pagination requests down to the KeyValue infrastructure. How the adapter executes limits, offsets, sorting, and total result counting depends on the query engine and backend. Therefore, distinguish Spring Data's pagination API from performance guarantees or physical pagination capabilities of a specific adapter.

## 1. Pagination Works by Page and Size

A pagination request typically has two basic pieces of information:

- **Page number:** the page index. Spring Data uses zero-based indexing, so the first page is page `0`.
- **Page size:** the maximum number of elements in a page. This value must be greater than `0`.

For example, if the page size is 20:

| Page number | Starting offset position | Maximum elements |
|---:|---:|---:|
| 0 | 0 | 20 |
| 1 | 20 | 20 |
| 2 | 40 | 20 |
| 3 | 60 | 20 |

Offset is calculated using the formula:

\[
\text{offset} = \text{pageNumber} \times \text{pageSize}
\]

With `pageNumber = 2` and `pageSize = 20`, the query starts at offset 40. This is the logical interpretation of pagination; the adapter may translate offset/limit into a backend-specific mechanism or handle it at the application layer.

## 2. Creating a `PageRequest`

`PageRequest` is an implementation of the `Pageable` interface. You can create a basic pagination request using `PageRequest.of(pageNumber, pageSize)`:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable pageable = PageRequest.of(0, 20);
```

This snippet requests the first page with up to 20 elements. `PageRequest.of` validates parameters: page number must be non-negative and page size must be greater than 0. If invalid values are passed, the method throws `IllegalArgumentException`.

You can create subsequent pages by changing the page number:

```java
Pageable firstPage = PageRequest.of(0, 20);
Pageable secondPage = PageRequest.of(1, 20);
Pageable thirdPage = PageRequest.of(2, 20);
```

Or use navigation methods on `Pageable`:

```java
Pageable pageable = PageRequest.of(0, 20);

Pageable next = pageable.next();
Pageable previous = pageable.previousOrFirst();
Pageable first = pageable.first();
```

These methods create a `Pageable` object corresponding to the new page while preserving the size and sort information of the original request.

## 3. Combining `PageRequest` with `Sort`

Pagination usually requires a stable order to prevent a record from appearing on multiple pages or being skipped when sort values tie. `PageRequest.of` has an overload that accepts `Sort`:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);
```

This example sorts by `createdAt` descending, then by `id` ascending. ID is added as a tie-breaker criterion when multiple records share the same creation timestamp. Ordering with a tie-breaker produces more stable results across queries.

You can create `PageRequest` instances with different orders for the same Repository method:

```java
Pageable newestFirst = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.desc("createdAt"), Sort.Order.asc("id"))
);

Pageable nameAscending = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.asc("name"), Sort.Order.asc("id"))
);
```

Properties used in `Sort` must correspond to properties recognized by the mapping/query engine. Do not pass arbitrary column names directly from user requests into `Sort`; validate properties against a whitelist and confirm that the adapter supports the field.

## 4. Declaring a Repository Accepting `Pageable`

A query method can accept a `Pageable` parameter and return `Page<T>`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    Page<Customer> findByStatus(
            CustomerStatus status,
            Pageable pageable
    );
}
```

`Customer` and `CustomerStatus` are domain types defined by the application. When the method is called, the Repository receives the `status` criterion along with pagination details. Spring Data parses the query method and delegates the request down to the corresponding repository infrastructure.

Example Repository invocation:

```java
Pageable pageable = PageRequest.of(0, 20);

Page<Customer> page = customerRepository.findByStatus(
        CustomerStatus.ACTIVE,
        pageable
);
```

This call requests up to 20 customers with status `ACTIVE` on the first page. The Repository configuration and the adapter's query execution must support the `Pageable` parameter for that query method. If the adapter or repository factory does not support paging as requested, choose another query/API or add a suitable implementation.

## 5. Reading Content and Metadata from `Page<T>`

`Page<T>` does not only contain the list of elements. It also provides information for the UI to render page navigation:

```java
Page<Customer> page = customerRepository.findByStatus(
        CustomerStatus.ACTIVE,
        PageRequest.of(0, 20)
);

List<Customer> customers = page.getContent();
long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();
int currentPage = page.getNumber();
int pageSize = page.getSize();
int numberOfElements = page.getNumberOfElements();
boolean hasNext = page.hasNext();
boolean hasPrevious = page.hasPrevious();
```

Commonly used methods:

| Method | Meaning |
|---|---|
| `getContent()` | List of elements on the current page |
| `getNumber()` | Current page number, starting from 0 |
| `getSize()` | Requested page size |
| `getNumberOfElements()` | Actual number of elements on the current page |
| `getTotalElements()` | Total number of elements matching the query criteria |
| `getTotalPages()` | Total number of pages based on total elements and page size |
| `hasNext()` | Whether a next page exists |
| `hasPrevious()` | Whether a previous page exists |
| `isFirst()` / `isLast()` | Whether the current page is the first/last page |
| `getSort()` | Sort information attached to the page |
| `getPageable()` | The `Pageable` information used to create the page |

`getNumberOfElements()` can be smaller than `getSize()` on the last page or when insufficient data remains. An empty page can occur if the caller requests a page number beyond the data range; do not assume an empty page always means the filter matched zero records.

## 6. Building an API Response from `Page`

A service can convert `Page<Customer>` into an API response DTO. For example:

```java
import java.util.List;

public record CustomerPageResponse(
        List<CustomerDto> content,
        int page,
        int size,
        long totalElements,
        int totalPages,
        boolean hasNext,
        boolean hasPrevious
) {
}
```

The service maps the content and preserves metadata:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

public CustomerPageResponse searchActiveCustomers(
        int pageNumber,
        int pageSize
) {
    Pageable pageable = PageRequest.of(
            pageNumber,
            pageSize,
            Sort.by(Sort.Order.desc("createdAt"), Sort.Order.asc("id"))
    );

    Page<Customer> result = customerRepository.findByStatus(
            CustomerStatus.ACTIVE,
            pageable
    );

    List<CustomerDto> content = result.getContent().stream()
            .map(CustomerDto::from)
            .toList();

    return new CustomerPageResponse(
            content,
            result.getNumber(),
            result.getSize(),
            result.getTotalElements(),
            result.getTotalPages(),
            result.hasNext(),
            result.hasPrevious()
    );
}
```

`CustomerDto.from` is an application-defined conversion method. Returning explicit metadata lets clients know the total result count and decide whether to show a next-page button. For large or sensitive data, include only necessary fields in the DTO.

## 7. Validating Page Number and Page Size from Requests

Do not pass raw `page` and `size` values from HTTP requests directly into `PageRequest`. Negative page numbers or zero sizes will be rejected; overly large page sizes can trigger resource-heavy queries.

Example bounds checking:

```java
private static final int DEFAULT_PAGE_SIZE = 20;
private static final int MAX_PAGE_SIZE = 100;

public Pageable createPageable(int page, int size) {
    if (page < 0) {
        throw new IllegalArgumentException("page must be >= 0");
    }

    int normalizedSize = size <= 0 ? DEFAULT_PAGE_SIZE : size;
    normalizedSize = Math.min(normalizedSize, MAX_PAGE_SIZE);

    Sort sort = Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.asc("id")
    );

    return PageRequest.of(page, normalizedSize, sort);
}
```

This example uses zero-based page numbers, substitutes a default for non-positive sizes, and caps at 100 elements. The policy for invalid sizes may alternatively be returning HTTP 400 rather than normalizing automatically; pick a consistent convention for your API. Also whitelist sort properties and directions if clients are allowed to choose ordering.

## 8. Page, Slice, and Plain Lists

`Page<T>` provides total element count and total page count. To produce this information, the infrastructure typically needs to determine the total number of results matching the query, which may incur extra counting work.

`Slice<T>` focuses on the current page content and whether a next page exists. It does not require total element count or total page count. If the UI only needs a "Next" button, `Slice` may be a better fit when supported by the repository/adapter.

| Return Type | Content | Total Metadata | When Suitable |
|---|---|---|---|
| `List<T>` | List of results | No page metadata | Small datasets or no pagination needed |
| `Slice<T>` | A slice of data | No total pages/elements required | Only need to know if a next page exists |
| `Page<T>` | A page of data | Includes total elements and total pages | UI needs to display page numbers or total count |

Do not choose `Page` merely to limit the number of elements. If total counts are unnecessary, evaluate `Slice` or a bounded query to avoid unnecessary counting cost.

## 9. Offset Pagination Limitations and Changing Data

`PageRequest` represents pagination by page number and page size, typically corresponding to offset/limit. This approach is straightforward and suits many admin screens. However, when data changes between two requests, offsets can cause results to shift.

For example:

1. The first request reads page 0 with 20 elements.
2. Before the client reads page 1, a new record is inserted at the beginning of the sorted list.
3. The page 1 request uses offset 20; an element that was previously at the end of page 0 may repeat on page 1.

Conversely, if a record before the offset is deleted, an element may be skipped. Stable sorting prevents non-deterministic ordering on tied values, but does not completely eliminate shifts caused by changing data.

For continuously changing data streams or very large datasets, consider cursor/keyset pagination if supported by the backend and repository. Keyset pagination uses the values of the last record on the previous page as a continuation point, instead of skipping a large number of elements by offset. This is a different strategy from traditional `PageRequest` and requires queries with matching ordering and continuation predicates.

## 10. Cost and Support of KeyValue Adapters

`Pageable` and `Page` are abstractions at the Spring Data layer. They do not guarantee that the adapter performs pagination in the backend. Some implementations can push sort, offset, and limit down to the backend; others may have to read many values, filter, sort, and then slice the page in memory.

With `MapKeyValueAdapter`, data lives in an in-process Map. You need to evaluate the number of values in the keyspace, scanning and sorting cost, as well as total count computation cost. Do not assume Map has indexes on entity properties or supports efficient pagination for large datasets.

Before relying on pagination in production, verify:

- The repository factory and query execution support `Pageable` for the method in use.
- Which layer the adapter handles sort, offset, and limit at.
- Whether calculating the total count causes additional reads or scans.
- Whether the sort includes a stable tie-breaker criterion, such as ID.
- Behavior when the page number exceeds the total number of pages.
- How results may shift when data changes between requests.

## 11. Testing `PageRequest` and `Page`

Test both request construction and the results returned from the repository:

1. Page numbers start at 0; `PageRequest.of(0, size)` creates a request for the first page.
2. Negative page numbers and non-positive page sizes are rejected or handled per service policy.
3. Page size does not exceed the configured API limit.
4. `Sort` is passed properly and includes a tie-breaker when needed.
5. `Page.getContent()` contains the exact elements belonging to the page.
6. `getTotalElements()` and `getTotalPages()` match the data qualifying for the query.
7. `hasNext()`, `hasPrevious()`, `isFirst()`, and `isLast()` accurately reflect page position.
8. The last page can contain fewer items than page size; out-of-range pages can be empty.
9. Integration tests verify that the adapter executes paging and counting as expected by the application.

Unit tests can verify how the service creates `PageRequest` and maps metadata to DTOs. Only integration tests with the actual adapter/backend can verify how queries are paginated, sorted, and counted.

## 12. Key Takeaways

- `PageRequest` is an implementation of `Pageable`, creating pagination requests with zero-based page numbers and page sizes greater than 0.
- `Sort` can be passed to `PageRequest.of` to define ordering; adding ID as the final criterion keeps results stable when primary fields tie.
- Repository methods accept `Pageable` and return `Page<T>` if the repository infrastructure and adapter support that execution mode.
- `Page.getContent()` retrieves page data; methods like `getTotalElements`, `getTotalPages`, `hasNext`, and `hasPrevious` provide navigation metadata.
- `Page` includes total count information, which may require extra counting work; `Slice` is suitable when you only need to know if a next page exists.
- Offset pagination can shift when data changes between requests; stable sorting does not completely eliminate this issue.
- `Pageable` does not guarantee efficient backend pagination by the adapter. Verify query execution, sorting, counting, and scanning costs for the specific adapter.
