# PagingAndSortingRepository and ListPagingAndSortingRepository

## Lesson Objectives

A catalog screen typically needs to fetch data in order, display only a portion of results, and allow moving to the next page. Spring Data Commons provides shared contracts for these needs through `PagingAndSortingRepository`, `ListPagingAndSortingRepository`, `Sort`, `Pageable`, and `Page`.

This lesson belongs to the **Repository Interfaces** chapter of the SPRING_DATA_COMMONS module. The focus is on choosing the right interface and understanding precisely what capabilities that interface introduces into the repository API.

After this lesson, you will be able to:

- Distinguish the return types of the two sorting repositories.
- Combine CRUD capabilities with pagination and sorting when the application needs both.
- Construct sorting and pagination requests using Commons types.
- Read the content and metadata of a `Page`.
- Avoid confusing `List`, a page of data, and the entire result set.
- Identify limits that must be verified on the specific storage module.

This lesson uses the interface hierarchy from Spring Data 3.0 onward. Starting from this milestone, sorting repositories no longer automatically extend CRUD repositories as in older lines; variants returning `List` are also provided to explicitly express the desired collection type.

## 1. Which Methods Do the Two Interfaces Provide?

### 1.1. PagingAndSortingRepository

The core contract can be summarized concisely as follows:

~~~java
interface PagingAndSortingRepository<T, ID>
        extends Repository<T, ID> {

    Iterable<T> findAll(Sort sort);

    Page<T> findAll(Pageable pageable);
}
~~~

This is an abridged snippet for reading the API, not source code to redeclare in your project. The types belong to the `org.springframework.data.repository` and `org.springframework.data.domain` namespaces respectively.

The two methods address two different needs:

- `findAll(Sort)`: fetches objects in the requested order, with no page limit in this contract.
- `findAll(Pageable)`: fetches results per a pagination request, returning a `Page<T>`.

The key point is that the overload accepting `Sort` returns `Iterable<T>`, while the overload accepting `Pageable` returns `Page<T>`.

### 1.2. ListPagingAndSortingRepository

This variant extends `PagingAndSortingRepository` and narrows the return type of the sorted full-retrieval operation:

~~~java
interface ListPagingAndSortingRepository<T, ID>
        extends PagingAndSortingRepository<T, ID> {

    @Override
    List<T> findAll(Sort sort);
}
~~~

The `findAll(Pageable)` method is still inherited and still returns `Page<T>`.

The word "List" in the interface name does not turn the paged result into `List<T>`. It expresses a more specific return type for the method taking `Sort`.

### 1.3. Comparison Table

| Capability | PagingAndSortingRepository | ListPagingAndSortingRepository |
| --- | --- | --- |
| `findAll(Sort)` | `Iterable<T>` | `List<T>` |
| `findAll(Pageable)` | `Page<T>` | `Page<T>` |
| Provides no-arg `findAll()` on its own | No, in the interface hierarchy discussed. | No. |
| Provides `save`, `findById`, `deleteById` on its own | No. | No. |
| Automatically limits element count for the `Sort` method | No. | No. |

A `Page<T>` provides its content via `getContent()` as a `List<T>` in both cases. Therefore, you do not need to switch to `ListPagingAndSortingRepository` just to obtain a page's elements as a list.

## 2. Relationship with CRUD Interfaces

### 2.1. Sorting and CRUD Are Separate Capabilities

In the current interface hierarchy used in this lesson, you can picture it as:

~~~mermaid
flowchart TD
    R["Repository"] --> C["CrudRepository"]
    C --> LC["ListCrudRepository"]
    R --> P["PagingAndSortingRepository"]
    P --> LP["ListPagingAndSortingRepository"]
~~~

Arrows point from the base interface to the extending interface. The two branches describe two distinct groups of capabilities.

If a repository only declares:

~~~java
public interface BookBrowseRepository
        extends PagingAndSortingRepository<Book, Long> {
}
~~~

then a variable of type `BookBrowseRepository` does not yet have `save` or `findById`. Do not rely on an older example and assume CRUD capabilities are always included.

### 2.2. Combining When Both CRUD and Sorting Are Needed

If you want CRUD and sorting operations with `Iterable` collections:

~~~java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface BookRepository
        extends CrudRepository<Book, Long>,
                PagingAndSortingRepository<Book, Long> {
}
~~~

If you want the corresponding multi-element operations to use `List`:

~~~java
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.ListPagingAndSortingRepository;

public interface BookRepository
        extends ListCrudRepository<Book, Long>,
                ListPagingAndSortingRepository<Book, Long> {
}
~~~

The two snippets are alternative choices for the same repository, not two identically named interfaces to place side by side.

With the second choice:

| Call | Result type |
| --- | --- |
| `findAll()` | `List<Book>` from the ListCrudRepository branch. |
| `findAll(sort)` | `List<Book>` from the ListPagingAndSortingRepository branch. |
| `findAll(pageable)` | `Page<Book>` from the pagination branch. |
| `findById(id)` | `Optional<Book>` from the CRUD branch. |
| `save(book)` | Saved object per the CRUD contract. |

Exposed capabilities depend on which interfaces you choose to extend. Interfaces returning `List` do not automatically add business behavior or different data optimization mechanisms.

In a JPA application, `JpaRepository` is a specialized option built on top of these shared capabilities. When studying Commons, identify the shared abstraction part accurately before selecting a module-specific interface.

## 3. Sorting with Sort

### 3.1. Sort Describes Ordering, Not Page Size

Example:

~~~java
Sort sort = Sort.by("title").ascending()
    .and(Sort.by("id").ascending());
~~~

This request sorts by `title` ascending, then uses `id` ascending as a tie-breaker.

Property strings typically reference the domain model, not physical column names. If a Java property is named `title` yet mapped to a differently named column, the repository side must still use the property path per the module's mechanism.

Do not pass a raw SQL fragment like `"title ASC, id ASC"` in place of the property list. `Sort` is not a place to write arbitrary SQL clauses.

With a repository returning `List`:

~~~java
List<Book> books = repository.findAll(sort);
~~~

the result includes the dataset matching `findAll`, in the requested order. This call does not automatically cap results at 10, 20, or 100 items.

### 3.2. Why Is a Secondary Sort Needed?

If multiple books share the same title, sorting only by title leaves their relative order unspecified. Adding ID as a secondary criterion establishes a deterministic order capable of distinguishing elements.

This is especially important when paginating. An insufficiently specific order can make page boundaries unpredictable even when the data has not changed.

However, a secondary sort does not create a consistent snapshot across multiple reads. If data is inserted, deleted, or modified between two requests, item positions can still shift.

### 3.3. Requesting No Sort

When deliberately needing no sort order:

~~~java
Iterable<Book> books = repository.findAll(Sort.unsorted());
~~~

If the repository is the List variant, the return type of the same call will be `List<Book>`.

`Sort.unsorted()` means no sorting is requested from this API. Do not infer that data will always be ordered by ascending ID, creation order, or the order observed in a previous run.

Options such as ignoring case or null-handling hints also depend on the capabilities of the module and data store. Commons can express a request that a specific module may not fully support.

## 4. Pagination with Pageable and PageRequest

`Pageable` describes a pagination request. `PageRequest` is one way to construct that value:

~~~java
Pageable request = PageRequest.of(
    0,
    20,
    Sort.by("title").ascending()
        .and(Sort.by("id").ascending())
);

Page<Book> page = repository.findAll(request);
~~~

The request above means:

- Page index 0, meaning the first page.
- Maximum page size of 20 items.
- Sorted by title then ID.

### 4.1. Page Indexes Start at 0

| Displayed page in everyday terms | page passed to PageRequest |
| --- | --- |
| First page | 0 |
| Second page | 1 |
| Third page | 2 |

If the UI uses 1-based numbering, the request-handling layer must convert before constructing `PageRequest`. Do not add or subtract 1 across multiple layers.

`PageRequest` requires a non-negative page index and a page size greater than 0. A maximum page size limit, such as 100 items, is a policy the application can enforce, not a universal default limit in Commons.

### 4.2. Do Not Confuse Page Number with Offset

With the standard page/size model:

~~~text
offset = page × size
~~~

For instance, page number 2 with size 20 corresponds to starting after the first 40 elements, not after 2 elements.

The formula describes position according to the pagination request. Actual execution and the cost of reaching that position depend on the storage module. An interface using `Pageable` does not guarantee that jumping to very deep pages is always cheap.

### 4.3. The Two Overloads Do Not Combine into Two Separate Parameters

The following inherited method does not exist in the two interfaces being studied:

~~~java
findAll(pageable, sort)
~~~

Sort order is carried inside `Pageable` itself, as in `PageRequest.of(page, size, sort)`. The `findAll(Sort)` overload is a different request that does not paginate.

If an application has a method accepting both parameters, it must be a custom-designed API rather than the default contract of these two interfaces.

## 5. Repository and Service Example in a JPA Application

This section illustrates using Commons abstractions on top of Spring Data JPA. Assume the application already configures a datasource, entity scanning, repository scanning, and compatible dependencies.

### 5.1. Book Domain

File `domain/Book.java`:

~~~java
package com.example.library.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "library_book")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private boolean available;

    protected Book() {
    }

    public Book(String title, boolean available) {
        this.title = title;
        this.available = available;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public boolean isAvailable() {
        return available;
    }
}
~~~

Mapping and ID generation strategy belong to the JPA side of the example. Commons does not require every domain of every data store to carry these annotations.

### 5.2. Repository Combining CRUD and List Sorting

File `repository/BookRepository.java`:

~~~java
package com.example.library.repository;

import com.example.library.domain.Book;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.ListPagingAndSortingRepository;

public interface BookRepository
        extends ListCrudRepository<Book, Long>,
                ListPagingAndSortingRepository<Book, Long> {

    Page<Book> findByAvailableTrue(Pageable pageable);
}
~~~

The repository has inherited methods for data operations plus a derived query retrieving only available books.

`findAll(Pageable)` does not automatically apply `available = true`. To filter by that condition, callers must invoke the declared query method.

### 5.3. Service Calling the Right Overloads

File `BookBrowseService.java`:

~~~java
package com.example.library;

import com.example.library.domain.Book;
import com.example.library.repository.BookRepository;
import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class BookBrowseService {

    private final BookRepository repository;

    public BookBrowseService(BookRepository repository) {
        this.repository = repository;
    }

    public Page<Book> browse(int page, int size) {
        Pageable request = createRequest(page, size);
        return repository.findAll(request);
    }

    public Page<Book> browseAvailable(int page, int size) {
        Pageable request = createRequest(page, size);
        return repository.findByAvailableTrue(request);
    }

    public List<Book> listAllByTitle() {
        return repository.findAll(titleOrder());
    }

    private Pageable createRequest(int page, int size) {
        if (page < 0) {
            throw new IllegalArgumentException(
                "Page index must not be negative"
            );
        }

        if (size < 1 || size > 100) {
            throw new IllegalArgumentException(
                "Page size must be between 1 and 100"
            );
        }

        return PageRequest.of(page, size, titleOrder());
    }

    private Sort titleOrder() {
        return Sort.by("title").ascending()
            .and(Sort.by("id").ascending());
    }
}
~~~

The three public methods represent three needs:

| Service method | Result and scope |
| --- | --- |
| `browse` | One page across all books. |
| `browseAvailable` | One page within the set of available books. |
| `listAllByTitle` | All books in order, with no page limit. |

The limit of 100 in the service is an example design decision. It does not apply to `listAllByTitle` because that method does not go through a `PageRequest`.

If you do not want to expose CRUD, you can extend only `ListPagingAndSortingRepository` in a lookup-focused repository. Combining it with `ListCrudRepository` in the example demonstrates how to declare when an application needs both capability groups.

## 6. Reading Content and Metadata of a Page

Example:

~~~java
Page<Book> result = repository.findAll(
    PageRequest.of(
        0,
        3,
        Sort.by("title").ascending()
            .and(Sort.by("id").ascending())
    )
);

List<Book> content = result.getContent();

int pageNumber = result.getNumber();
int requestedSize = result.getSize();
int elementsOnThisPage = result.getNumberOfElements();
long totalElements = result.getTotalElements();
int totalPages = result.getTotalPages();
boolean hasNext = result.hasNext();
~~~

The values do not share the same meaning:

| API | Meaning |
| --- | --- |
| `getContent()` | List of elements belonging to the current page. |
| `getNumber()` | Current page index, starting from 0. |
| `getSize()` | Page size per the request/result metadata. |
| `getNumberOfElements()` | Actual number of elements on the current page. |
| `getTotalElements()` | Total number of elements in the result set represented by the query. |
| `getTotalPages()` | Total number of pages based on page size. |
| `hasNext()` | Whether a next page exists according to the result metadata. |

The last page may contain fewer elements than the requested size. For example, if the page size is 3 and the last page holds only 1 element, `getSize()` and `getNumberOfElements()` are not equal.

For a query filtering available books, `getTotalElements()` reflects the total number of books matching that query condition, not the total count of all books in the data store.

Do not switch to keeping only `getContent()` if callers still need total page count or next-page status. A standalone `List` does not carry that metadata.

## 7. Observing with a Small Dataset

Assume the data does not change during inspection and is ordered by `title ASC, id ASC` as follows. IDs in the table are purely illustrative.

| ID | title |
| --- | --- |
| 10 | Core |
| 11 | Core |
| 12 | Data |
| 13 | JPA |
| 14 | Mongo |
| 15 | Redis |
| 16 | Spring |

With page size 3:

| Request | Content by ID | Elements on page | Total elements | Total pages |
| --- | --- | --- | --- | --- |
| `PageRequest.of(0, 3, sort)` | 10, 11, 12 | 3 | 7 | 3 |
| `PageRequest.of(1, 3, sort)` | 13, 14, 15 | 3 | 7 | 3 |
| `PageRequest.of(2, 3, sort)` | 16 | 1 | 7 | 3 |

Compare with:

~~~java
List<Book> all = repository.findAll(sort);
~~~

The unpaged result contains all 7 objects in order, rather than just a batch of 3 objects.

The two books titled Core have a clear order thanks to the secondary ID sort. Without the ID criterion, you should not rely on one run happening to return ID 10 before ID 11.

A page beyond the data range can have empty content. Empty content on a single page does not prove the entire dataset has no elements; inspect the metadata and check the requested page index.

### Moving Pages Using Result Metadata

~~~java
Page<Book> current = repository.findAll(
    PageRequest.of(0, 3, sort)
);

if (current.hasNext()) {
    Page<Book> next = repository.findAll(
        current.nextPageable()
    );
}
~~~

Check `hasNext()` before using the next-page request. When no next page exists, `nextPageable()` may return an unpaged value; do not keep calling blindly and unintentionally alter query meaning.

## 8. Common Confusions Around List, Page, and Slice

### 8.1. List Is Not a Page with Metadata

`List<Book>` only represents a Java-typed collection. The type does not indicate whether the collection is the entire result or a subset, nor does it provide the query's total element count.

In `ListPagingAndSortingRepository`, `findAll(Sort)` has no limit parameter and is not a safeguard against fetching too much data.

Conversely, `findAll(Pageable)` returns `Page<Book>` in both interfaces. It is the parameter and method contract that determine pagination behavior, not the word "List" in the interface name.

### 8.2. Iterable Does Not Guarantee Lazy Processing

The fact that `PagingAndSortingRepository.findAll(Sort)` returns `Iterable` does not promise that data is read incrementally from the store or that a very large dataset can be processed in constant memory.

Likewise, choosing the `List` variant does not automatically make queries faster or slower. Examine the module's execution strategy and actual data volume.

### 8.3. Page Carries Total Element Count, Slice Does Not Require That Total

A `Page` provides total elements and total pages. To produce that metadata, the module may need an additional count query; in some situations it can infer the total without running a separate count query.

If the UI only needs to know whether more items follow, a query returning `Slice` may be suitable when the module supports it. For example, another method can be declared:

~~~java
Slice<Book> findSliceByAvailableTrue(Pageable pageable);
~~~

This is an additional query method; it requires importing `org.springframework.data.domain.Slice` and storage module support.

You cannot change the inherited method signature to:

~~~java
Slice<Book> findAll(Pageable pageable);
~~~

to replace the method returning `Page<Book>` within the same inheritance hierarchy. `Slice` is a broader supertype of `Page`, so that change is not a valid return-type override in Java.

Choose a separate query method or an appropriate repository contract if you want to use `Slice`. Switching the interface to the List variant does not turn the inherited pagination method into `Slice`.

## 9. Put Filter Conditions into the Query Before Paginating

A common design mistake is fetching a page of all books and then filtering available books in Java.

~~~text
Fetch 20 arbitrary books by page
    -> filter available in memory
    -> only a few books remain
~~~

With that approach, the post-filter content size and total metadata no longer accurately describe the available-books screen. Matching books sitting on other pages are also missed.

In the example, the proper expression is:

~~~java
Page<Book> availableBooks =
    repository.findByAvailableTrue(request);
~~~

The filter condition becomes part of the query that the module executes before forming the matching result page.

The same principle applies to derived queries, Query by Example, or other query mechanisms supported by the module. The two interfaces studied here provide the pagination/sorting foundation; they do not automatically design every application filter condition.

## 10. Responsibility Boundaries and Performance

### 10.1. Commons Expresses the Request, the Module Executes It

Commons provides:

- The `PagingAndSortingRepository` contract and its List variant.
- `Sort`, `Pageable`, and `PageRequest` to express requests.
- `Page` along with result metadata.

The storage module decides how to execute the request based on the model, driver, and data store capabilities.

Therefore, the same `PageRequest` does not guarantee every module supports the same pagination strategy or has comparable cost. Having the interface on the classpath also does not mean every capability combination is implemented by every module.

### 10.2. Deep Pages Can Be Expensive

A page request with a large offset can force the system to process or skip substantial data before returning the needed slice. Proper indexes can help the query, but they do not turn every pagination pattern into constant-cost access.

If the application needs deep traversal or continuous scrolling over large datasets, you may need to evaluate cursor, keyset, or scrolling approaches depending on module capabilities. Switching from `PagingAndSortingRepository` to `ListPagingAndSortingRepository` does not enable those mechanisms.

### 10.3. Total Element Count Is Also a Data Query

When using `Page`, verify whether the UI genuinely needs the total result count. Count queries can be expensive for certain filter conditions or data structures.

If choosing `Slice` or another approach to avoid totals, still examine the cost of accessing the main data slice. Lacking a total count does not automatically make every paginated query cheap.

### 10.4. Pagination Does Not Guarantee Consistency Across Multiple Calls

If data changes between fetching page 0 and page 1, users may observe items shifting, repeating, or disappearing from expected positions.

Sorting with a tie-breaking criterion is necessary for deterministic ordering, yet it does not replace system-level transaction design, snapshots, or traversal strategies.

### 10.5. Unpaged Must Be Used Intentionally

You can express an unpaged request with:

~~~java
Page<Book> all = repository.findAll(Pageable.unpaged());
~~~

With modules supporting that call, the result is no longer bounded by a page size like `PageRequest`. The return type remains `Page`, yet the presence of `Page` alone does not guarantee the data has been bounded.

When you need all results sorted, the `findAll(Sort)` overload expresses that intent more directly. In both cases, the data volume must still fit the intended use.

## 11. Common Errors and How to Diagnose Them

| Symptom | Cause to check | Adjustment |
| --- | --- | --- |
| Cannot call `save` after switching interfaces. | Repository only extends a sorting repository in the CRUD-separated API line. | Also extend `CrudRepository` or `ListCrudRepository` if the API needs writes. |
| Cannot call no-arg `findAll()`. | No CRUD branch provides that method. | Choose the right contract or call the parameterized overload as needed. |
| Cannot assign `findAll(sort)` result to `List`. | The current interface returns `Iterable`. | Use the List variant or handle per the `Iterable` contract. |
| Using ListPaging, yet the `pageable` method still returns `Page`. | This is the interface's proper contract. | Extract content via `getContent()` or keep the `Page` if metadata is needed. |
| First page is not as expected. | Confused 0-based index or shifted indexes across multiple layers. | Standardize the convention between UI and service. |
| Order across pages is unclear. | Missing `Sort` or missing tie-breaker when values collide. | Add a suitable secondary sort and account for data changes between reads. |
| A page has fewer elements even though more matching data exists. | Filtered in memory after fetching the page. | Move the condition into the query before paginating. |
| Sort field name causes an error. | Wrong domain property or using a column name instead of property name. | Check mapping and property paths supported by the module. |
| Unexpectedly loaded all data. | Called the `Sort` overload or passed unpaged. | Inspect the exact parameter object and overload invoked. |
| Fetching `Page` is slow. | Main query, page offset, count query, or missing index. | Identify the expensive part before choosing an optimization path. |

If upgrading from an older Spring Data line, verify which interfaces your repository actually extends. Add needed CRUD capabilities on the repository declaration rather than adding ad-hoc methods just to silence individual compiler errors.

Do not assume a non-working repository method is caused by a missing interface. Module configuration, mapping, compatible dependencies, and data store capabilities still must be checked.

## 12. Practice Exercises

### Exercise 1: Choosing the Right Interface Hierarchy

A management feature needs to:

- Save and find books by ID.
- Retrieve all books in order as a `List`.
- Retrieve a `Page` of books per a pagination request.

A suitable choice is combining `ListCrudRepository<Book, Long>` and `ListPagingAndSortingRepository<Book, Long>` in a module with matching support.

If the feature only browses with pagination and sorting and should not expose CRUD, you can extend only the sorting repository matching the desired collection type.

### Exercise 2: Reading Metadata

With 7 elements and page size 3, determine:

1. The index of the last page.
2. The actual number of elements on the last page.
3. The difference between `getSize()` and `getNumberOfElements()` on that page.
4. The result of `hasNext()` when on the last page.

Answer assuming an unchanged dataset: the last page has index 2, contains 1 element, requested size is 3, and there is no next page.

### Exercise 3: Distinguishing Two Overloads

Compare:

~~~java
repository.findAll(
    Sort.by("title").ascending()
);
~~~

with:

~~~java
repository.findAll(
    PageRequest.of(
        0,
        10,
        Sort.by("title").ascending()
    )
);
~~~

The first call requests the entire sorted result set, while the second requests the first page of up to 10 items and returns `Page` metadata. With the List variant, that distinction stays the same.

When designing a repository, decide three things separately: whether CRUD is needed, whether full retrieval needs `Iterable` or `List`, and whether queries need all data or a page. These three decisions let you choose the right interfaces and methods without attributing extra guarantees to a repository's name.