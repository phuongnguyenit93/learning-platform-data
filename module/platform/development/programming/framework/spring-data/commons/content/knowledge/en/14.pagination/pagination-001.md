# Pageable and PageRequest with Zero-Based Page Indexing

## Lesson Objectives

Pagination divides a query result set into chunks of a requested size. In Spring Data Commons, `Pageable` describes a pagination request, while `PageRequest` is a commonly used implementation for creating that request. The fundamental rule is **zero-based page indexing**.

After this lesson, you will be able to:

- Distinguish a pagination request from the result data of a page.
- Create a `PageRequest` with explicit page index, size, and ordering.
- Calculate the offset accurately and avoid off-by-one page errors.
- Convert between 1-based display page numbers and 0-based internal indices.
- Handle empty pages, out-of-bounds pages, unpaged requests, and input limits.

The examples use synchronous repositories. Spring Data Commons provides the abstraction; the storage module determines how limits, offsets, ordering, and result types are applied on the actual backend.

## 1. Page Request and Page Result Are Two Different Objects

| Component | Role |
| --- | --- |
| `Pageable` | Contract describing the requested page position, size, and ordering |
| `PageRequest` | A concrete value implementing `Pageable` |
| `Sort` | Describes the ordering of elements before taking a slice of results |
| `Page<T>` | Page content along with metadata such as total elements and total pages |
| `Slice<T>` | A slice of data with information on whether a next slice exists, without requiring a total count like Page |

Usage flow:

```text
Create a Pageable request
        ↓
Pass it to a store-supported repository method
        ↓
Backend filters, sorts, and fetches the corresponding slice of data
        ↓
Receive results according to the declared return type
```

Creating a `PageRequest` does not execute a query and does not know how many elements exist in the database. It only carries the request. Information about "whether there is a next page" must be determined from the result or an appropriate query mechanism.

`PageRequest` is also not a list for manually slicing any Java collection. Applying it to a query is the responsibility of the repository module.

## 2. Creating a PageRequest: The First Page Is 0

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable firstPage = PageRequest.of(0, 20);
```

The two arguments are:

```text
0  → index of the first page
20 → maximum number of elements requested for one page
```

Next examples:

```java
Pageable secondPage = PageRequest.of(1, 20);
Pageable thirdPage = PageRequest.of(2, 20);
```

| Page displayed to the user | Index passed to PageRequest |
| --- | --- |
| Page 1 | `0` |
| Page 2 | `1` |
| Page 3 | `2` |

`PageRequest.of(1, 20)` requests the second page. It is not the first page with twenty elements.

### Factory Validity Conditions

- The page index must be greater than or equal to `0`.
- The page size must be greater than `0`.
- When using an overload with `Sort`, a valid Sort object must be passed, which can be `Sort.unsorted()` if no ordering is required.

Values such as `PageRequest.of(-1, 20)` or `PageRequest.of(0, 0)` are invalid and rejected, typically with an `IllegalArgumentException`. There is no need to wait until query execution to detect these values.

`size = 0` is not a way to express "fetch all". The unpaged case has its own abstraction.

## 3. Offset Is Calculated from Page Index and Size

With offset-based pagination:

```text
 offset = pageIndex × pageSize
```

If the size is 20:

| pageIndex | pageSize | offset | Conceptual position, 0-based |
| --- | --- | --- | --- |
| 0 | 20 | 0 | Starts at element 0 |
| 1 | 20 | 20 | Starts at element 20 |
| 2 | 20 | 40 | Starts at element 40 |
| 3 | 20 | 60 | Starts at element 60 |

You can read the request via the API:

```java
Pageable pageable = PageRequest.of(2, 20);

int pageIndex = pageable.getPageNumber(); // 2
int pageSize = pageable.getPageSize();    // 20
long offset = pageable.getOffset();      // 40
```

`getOffset()` returns a `long`. When needing to calculate it manually for a custom adapter, use `long` arithmetic at the right point, such as `(long) pageIndex * pageSize`, instead of multiplying two `int` values and only then converting a potentially overflowed result to `long`.

For standard Spring Data repositories, you should use the information from `Pageable` rather than calculating another offset separately and passing two potentially conflicting position sources at the same time.

### Offset Is Not a Record Identifier

An offset of 40 means skipping the first forty elements of **the filtered and sorted set**. It does not mean finding the record with `id = 40` or starting from id 40.

If identifiers have gaps, filter conditions change, or the ordering differs, the offset is still applied over that query's result set.

## 4. Combining Sort Before Pagination

Suppose the product domain has the following properties:

```text
Product
├── id: Long
├── tenantId: String
├── name: String
├── active: boolean
└── createdAt: Instant
```

Requirement to display the newest products first:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
);

PageRequest pageable = PageRequest.of(0, 20, sort);
```

`Sort` resides inside the `PageRequest` request; there is no need to keep another unrelated ordering outside and hope the backend combines them properly.

The conceptual order is:

```text
Filter to the right data scope
        ↓
Sort by createdAt DESC, id DESC
        ↓
Skip offset elements
        ↓
Take at most pageSize elements
```

This is the semantic model of the request, not a description of every physical step in the database execution plan.

### A Tie-Breaker Key Helps Determine Order

Many products may share the same `createdAt`. Adding `id` helps distinguish them if `id` is unique within the query scope.

Using only `PageRequest.of(0, 20)` is a request with no sort criteria from this object. The backend is not required to return a stable order just because you are paginating.

Names in `Sort` are typically domain properties recognized by the module, such as `createdAt`, not automatically SQL column names like `created_at`. Collation, nested paths, and null ordering must match the store.

## 5. Passing Pageable to a Query Method

Illustrative repository:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

interface ProductRepository extends Repository<Product, Long> {

    Page<Product> findByTenantIdAndActiveTrue(
            String tenantId, Pageable pageable);
}
```

The example requires a mapped domain, a connection, and a repository module that supports derived queries with this return type.

Invocation:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")
        )
);

Page<Product> page = repository.findByTenantIdAndActiveTrue(
        tenantId, pageable);
```

In the signature above:

- `tenantId` is the value used for the data condition.
- `ActiveTrue` is the status condition in the method name.
- `Pageable` is the special parameter controlling page retrieval and ordering.
- `Page<Product>` is the result contract requested by the caller.

Do not append `AndPageable` to the method name, and do not treat the `Pageable` object as a value to compare against a field of `Product`.

### Pagination Does Not Replace Filtering or Authorization Checks

Each page must be fetched within the same defined data scope. If an endpoint lets callers choose an arbitrary tenant without an authorization check, returning only twenty elements does not solve the data access issue.

When switching pages, filter and sort conditions must remain consistent with the query contract. Changing conditions while reusing the old page index can lead users to an empty page in a completely different set.

## 6. Reading Page: Distinguishing Requested Size from Actual Element Count

With `Page<Product> page`, commonly used information includes:

| API | Meaning |
| --- | --- |
| `getContent()` | List of elements in the page |
| `getNumber()` | Current page index, starting from 0 |
| `getSize()` | Requested page size |
| `getNumberOfElements()` | Actual number of elements in the page content |
| `getTotalElements()` | Total number of matching elements according to Page's count result |
| `getTotalPages()` | Total number of pages based on the page size |
| `hasContent()` | Whether the page content has any elements |
| `hasNext()` | Whether there is a next page according to result metadata |
| `hasPrevious()` | Whether there is a previous page according to the page position |

Suppose there are 53 matching products and the page size is 20:

| pageIndex | Actual element count | Total elements | Total pages |
| --- | --- | --- | --- |
| 0 | 20 | 53 | 3 |
| 1 | 20 | 53 | 3 |
| 2 | 13 | 53 | 3 |

The last page has `getSize() = 20` but `getNumberOfElements() = 13`. The requested size is a limit, not a guarantee that there will always be that many elements.

The total number of pages in the example is 3, so the page indices with data are 0, 1, and 2. Do not use `getTotalPages()` as the last page index.

If there is no data, an empty `Page` may have 0 total pages. Handle this state separately rather than computing a negative last page index and creating a `PageRequest` from it.

### Content and Total Metadata Can Have Different Costs

To construct a `Page`, the module usually needs to determine the total number of elements, possibly via an additional count query. One should not claim that every `Page` always executes exactly two queries: the infrastructure may optimize or skip the count in situations where sufficient information is already available.

With concurrently changing data, the consistency between page content and total count also depends on execution strategy, transactions, and the backend. `Page` is a contract providing metadata, not an automatic snapshot across all reads.

## 7. Converting 1-Based Page Numbers from the UI

User interfaces often display "Page 1", while internally 0-based indexing is still used. An external API may choose either a 0-based or 1-based convention; one choice should be clearly documented.

| Endpoint contract | First page request | Internal index |
| --- | --- | --- |
| 0-based API | `page=0` | 0 |
| 1-based API | `page=1` | 0 after conversion |

These are two different contract choices. Do not interpret the same `page=1` parameter in two ways within the same endpoint.

### 7.1. Example Endpoint Accepting 1-Based Page Numbers

Illustrative application policy:

- `page` must be 1 or greater.
- `size` must be between 1 and 100.
- The repository always receives a 0-based index.

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

final class ProductPageRequests {

    private ProductPageRequests() {
    }

    static Pageable fromOneBasedInput(int page, int size) {
        if (page < 1) {
            throw new IllegalArgumentException("page must start from 1");
        }

        if (size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "size must be between 1 and 100");
        }

        int pageIndex = page - 1;

        Sort sort = Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")
        );

        return PageRequest.of(pageIndex, size, sort);
    }
}
```

The limit of 100 is a policy of this example, not a general limit of `PageRequest`.

Calling `fromOneBasedInput(1, 20)` creates an internal request for page 0. Calling with page 0 is rejected under this external contract.

### 7.2. Convert in Only One Place

If the web layer or an argument resolver is already configured to convert 1-based page numbers to a 0-based `Pageable`, the service must not subtract 1 again.

Double-conversion bugs can turn the first page into a negative index or shift every page. Choose one place responsible for conversion, then keep `Pageable` following a consistent internal convention.

When returning metadata externally, if the API uses 1-based page numbers, you can convert `page.getNumber() + 1` at the response boundary. Do not change the rules of `PageRequest` itself to match display labels.

## 8. Navigation: A New Pageable Does Not Mean a New Query

Example:

```java
PageRequest current = PageRequest.of(0, 20, sort);

Pageable next = current.next();
Pageable previous = current.previousOrFirst();
Pageable first = current.first();
```

These methods create requests for the corresponding positions. They do not call the database yet.

- `next()` increments the page index from the current request.
- `previousOrFirst()` steps back one page, or stays at the first page if already at the start.
- `first()` creates a request for the first page with the corresponding size/ordering information.

`current.next()` does not know whether the next page has data. `Pageable` itself does not contain the total number of elements.

### Rely on Page When Deciding Whether to Proceed

```java
if (page.hasNext()) {
    Pageable nextRequest = page.nextPageable();

    Page<Product> nextPage =
            repository.findByTenantIdAndActiveTrue(
                    tenantId, nextRequest);

    // Use nextPage according to the application flow.
}
```

Checking `hasNext()` makes the intent explicit. Do not treat `nextPageable()` as a signal that there is always a next page; at the boundary with no following page, the API can return an unpaged representation.

Similarly, `hasPrevious()` reflects the page position. It does not execute a new query to verify that the previous page still has data after concurrent changes.

### PageRequest Is Immutable

```java
PageRequest current = PageRequest.of(0, 20, sort);
current.next();

// current is still the request for page 0.
```

You need to keep the returned object if you want to use the new request. With APIs like `withPage(...)` or `withSort(...)` in the `PageRequest` hierarchy in use, the principle of creating a new value also applies.

## 9. Empty Pages and Out-of-Bounds Pages

There are at least two reasons why a page's content is empty:

1. No elements match the criteria.
2. Matching elements exist, but the requested index is beyond the available data.

With 53 elements and size 20, requesting `pageIndex` 3 starts at offset 60. In a normal execution with stable data, that page's content is empty even though the total element count remains 53.

`PageRequest` does not know on its own that this request is out of bounds to reject it at the factory. The query needs to be executed or appropriate total information must be known beforehand.

The application needs to define a policy:

| Policy | Behavior |
| --- | --- |
| Allow out-of-bounds pages | Return empty content along with metadata per the contract |
| Reject out-of-range requests | Validate at the appropriate layer and return the specified error |
| Navigate UI to a valid page | Perform intentionally, avoiding silent request changes that cause confusion |

There is no universal requirement that every repository must throw an error when the index exceeds the total number of pages.

When a user changes filters, it is usually best to reset the index to the first page by UI design. For example, page ten of all products may not exist in a set that only has a few products after searching by name.

## 10. `Pageable.unpaged()` and Limits of the Unpaged State

When an API supports disabling pagination, it can be expressed explicitly:

```java
Pageable pageable = Pageable.unpaged();
```

Do not use `null` or `size = 0` as a substitute for this intent.

`unpaged` does not have all the positional parameters of a normal `PageRequest`. Calls to get page number, size, or offset on an unpaged representation may throw `UnsupportedOperationException`.

For code handling both cases:

```java
if (pageable.isPaged()) {
    long offset = pageable.getOffset();
    int limit = pageable.getPageSize();

    // Use offset and limit for an adapter that supports pagination.
} else {
    // Handle the unpaged branch according to the adapter's contract.
}
```

The snippet illustrates a custom adapter handling the request; standard repositories typically already have the module's corresponding logic.

Unpaged queries can return a large dataset. Only enable this option when appropriate for the requirements and how the data is consumed; a public endpoint requiring size limits should not accidentally turn invalid input into unpaged.

## 11. Same Pageable, Different Possible Result Types

Not every method accepting `Pageable` needs to return `Page`. Common contracts, when supported by the store:

| Return type | What the caller receives |
| --- | --- |
| `Page<Product>` | Content and total element/page metadata |
| `Slice<Product>` | Content and information on whether a next slice exists |
| `List<Product>` with Pageable | Limited slice of data as requested, without full page metadata |

Independent choice examples:

```java
Page<Product> findByTenantId(
        String tenantId, Pageable pageable);

Slice<Product> findByTenantIdAndActiveTrue(
        String tenantId, Pageable pageable);

List<Product> findByTenantIdAndNameStartingWith(
        String tenantId, String prefix, Pageable pageable);
```

The signatures need to import the corresponding types. You cannot declare two methods with the exact same name and parameter list and only change the return type to overload in Java.

If the screen needs the total number of pages, `Page` fits that need. If there is only a "Next" button, `Slice` can suffice and avoid unnecessary total count requirements. `Slice` typically determines whether more data follows by fetching an extra element according to the module's mechanism, without providing an overall total like `Page`.

If retrieving a `List`, you should not rely solely on `list.size() == pageSize` to conclude there is definitely a next page: the dataset might end right at a full page.

## 12. Input Limits and Offset Cost

`PageRequest` checks basic validity, but does not enforce every application policy.

| Decision to make | Example |
| --- | --- |
| Default size | 20 per a screen's design |
| Maximum size | 100 based on application capacity and goals |
| Maximum accepted index | Limit if the product does not need to navigate to very deep offsets |
| Allowed sort properties | A known set of names or business choices |
| Behavior on invalid input | Reject explicitly or normalize per the published contract |

Large offsets can be expensive because the backend still needs to process or scan through a significant range of data before returning the requested portion. Exact cost depends on indexes, filters, ordering, and storage technology.

`getOffset()` returning `long` does not mean every backend supports all `long` values or that every page depth has equivalent performance. For high-volume sequential processing, consider scroll/keyset or cursor mechanisms supported by the store.

Ordering with a tie-breaker key helps determine position among equal elements, but changing data can still cause offset pagination to duplicate or skip elements between requests. Consistency requirements should be evaluated separately rather than treating pagination as an automatic snapshot.

Useful cases to verify:

- First page 0, next page 1, and the offset formula.
- 1-based UI input converted only once.
- Negative size, size 0, and size exceeding application limits.
- Empty set, partial last page, and out-of-bounds page.
- Multiple elements sharing the primary sort value.
- Changing filters while on a large page index.
- The unpaged branch if the API genuinely allows it.

## 13. Self-Check Exercises

### Exercise 1: Index and Position

What user-facing 1-based page does `PageRequest.of(2, 15)` request, and what is the offset?

**Answer Hint:** The third page, with an offset of 30. The backend starts fetching after the first thirty elements of the filtered and sorted set.

### Exercise 2: Last Page

There are 45 elements, size 20. What are the page indices with data, and how many elements are on the last page?

**Answer Hint:** The indices are 0, 1, 2. The last page has 5 elements; the requested page size remains 20.

### Exercise 3: Double Conversion

The web layer received `page=1` per the external convention and created a `Pageable` with `pageIndex` 0. Should the service subtract 1 again?

**Answer Hint:** No. Convert at a single boundary. Internally it is already a 0-based index.

### Exercise 4: Size Equal to 0

Can `PageRequest.of(0, 0)` be used to fetch all data?

**Answer Hint:** No. Size must be greater than 0. If the contract allows no pagination, use `Pageable.unpaged()` and handle that state properly.

### Exercise 5: Is There a Next Page?

A `Pageable` object is currently at page 5. Does calling `next()` confirm the backend has data at page 6?

**Answer Hint:** No. It only creates a new position request. Information from `Page`/`Slice` or an appropriate query mechanism is needed to decide whether following data exists.

### Exercise 6: List Exactly Matching Size

A query returns a `List` with exactly 20 elements for size 20. Is it certain that there is a next page?

**Answer Hint:** No. The total dataset could end right at the last element of this page. Choose `Slice` or `Page` if the caller needs the corresponding navigation metadata.

## Key Takeaways

- `PageRequest` uses zero-based indexing and requires a size greater than 0.
- Offset equals page index times size; it is not a record identifier.
- `Pageable` is the request, while `Page`/`Slice` or a collection is the result with its own contract.
- Convert 1-based display page numbers at a single boundary, then keep a consistent internal convention.
- `Sort` with a tie-breaker key, input limits, and store capabilities determine actual pagination quality.
