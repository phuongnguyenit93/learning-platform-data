# Limits, Pagination, and Version-Dependent Return Types

Spring Data KeyValue repositories provide read-by-ID, list retrieval, sorting, and pagination operations. However, not every return type recognized by Spring Data Commons is supported by every store. When designing query methods, consider the Spring Data version, repository interface, QueryCreator/QueryEngine, and adapter capabilities together.

This lesson focuses on Map-backed KeyValue repositories and common repository contracts. Return types or features marked as store-dependent should be verified against the actual adapter version before being adopted in an application.

## 1. Distinguishing Result Types

A query method can return a single entity, a collection of results, or a structure containing pagination metadata.

| Return Type | Meaning | Things to Note |
|---|---|---|
| `Product` | A single entity | Must have at most one result; returns `null` if none found, throws a result-size error if multiple found |
| `Optional<Product>` | Zero or one entity | Returns `Optional.empty()` if none found; multiple results still cause an error |
| `List<Product>` | List of results | Suitable when iterating or processing the entire result set; may consume significant memory |
| `Iterable<Product>` / `Collection<Product>` | Iterable collection of results | Traditional return type across many repository APIs |
| `Page<Product>` | A page with total element count and total page count | Requires a `Pageable` parameter; usually requires a count query |
| `Slice<Product>` | A slice of data and whether a next page exists | Requires `Pageable`; does not provide total element count |
| `Stream<Product>` | Stream for processing results | Use only when supported by the store; streams must be closed |
| `Streamable<Product>` | Convenient wrapper over a result set | Does not imply streaming queries from the backend |

Types such as `Mono`, `Flux`, `Window`, `Future`, and `CompletableFuture` also depend on reactive, scrolling, or asynchronous infrastructure. The fact that Spring Data Commons recognizes a return type does not guarantee that a Map repository can execute it.

## 2. Basic Repository API and Pagination

`KeyValueRepository<T, ID>` provides CRUD along with sorting and pagination operations. Example:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

A page can be requested using `Pageable`:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(Sort.Direction.ASC, "name")
);

Page<Product> page = productRepository.findAll(pageable);

List<Product> products = page.getContent();
long totalProducts = page.getTotalElements();
int totalPages = page.getTotalPages();
~~~

`PageRequest.of(page, size)` uses a 0-based page index. The example above fetches the first page of up to 20 products, sorted by name ascending.

`findAll(Pageable)` returns `Page<T>`, which contains page content and total metadata. In KeyValue repository implementations, pagination uses a bounded data range and counts entities to construct the `Page`. With a Map-backed store, limiting the returned items does not mean the Map has database-style indexes.

You can use `Sort` if you only need ordering:

~~~java
List<Product> products = productRepository.findAll(
    Sort.by(Sort.Direction.DESC, "price")
);
~~~

Ensure that the property used for sorting exists on the entity and that the query engine/adapter supports accessing that property.

## 3. Pagination for Query Methods

Query methods can accept `Pageable` to apply dynamic pagination to conditions derived from the method name:

~~~java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    Page<Product> findByActiveTrue(Pageable pageable);

    Slice<Product> findByCategory(String category, Pageable pageable);

    List<Product> findByActiveTrue(Pageable pageable);

    List<Product> findByCategory(String category, Sort sort);
}
~~~

The first three return types illustrate different choices when `Pageable` is used:

- `Page<Product>` returns page content along with total element count and total page count.
- `Slice<Product>` only indicates whether a next page exists.
- `List<Product>` returns the content of the requested range without building `Page` metadata.

Do not declare both `Pageable` and `Sort` in the same query method. `Pageable` can already carry sorting information. Similarly, do not combine `Pageable` with `Limit`, as both define result-count limits.

The examples above depend on the store's query method capabilities. With Map repositories, run integration tests against the exact Spring Data KeyValue version and configured adapter to confirm that return types, sorting, and pagination execute properly.

## 4. How Do Page and Slice Differ?

`Page` and `Slice` both limit the number of returned results, but they provide different amounts of metadata.

| Criterion | Page | Slice |
|---|---|---|
| Current page content | Yes | Yes |
| Total element count | Yes | No |
| Total page count | Yes | No |
| Check for next page | Yes | Yes |
| Count query needed | Typically yes | No full count needed |
| When to use | UI needs to display total pages | Sequential traversal, only need to know if more data remains |

Example fetching a Page:

~~~java
Page<Product> page = productRepository.findByActiveTrue(
    PageRequest.of(0, 20)
);

System.out.println("Product count: " + page.getTotalElements());
System.out.println("Page count: " + page.getTotalPages());
~~~

Example iterating through Slices:

~~~java
Pageable pageable = PageRequest.of(0, 100);
Slice<Product> slice;

do {
    slice = productRepository.findByActiveTrue(pageable);

    slice.getContent().forEach(this::process);

    pageable = slice.nextPageable();
} while (slice.hasNext());
~~~

With `Page`, obtaining the total element count may require an extra count operation. With the Map adapter, counting typically has to traverse data in the keyspace, which can be costly when the entity count is large. `Slice` avoids the full-count requirement, yet still needs the query engine to apply the limit and check whether subsequent elements exist.

## 5. Limiting Results with First, Top, and Limit

If you only need a maximum number of results, you can use the `First` or `Top` keywords in the method name:

~~~java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    Product findFirstByOrderByPriceAsc();

    List<Product> findTop10ByActiveTrueOrderByPriceDesc();

    List<Product> findFirst5ByCategoryOrderByNameAsc(String category);
}
~~~

If no number is written after `First` or `Top`, the default limit is one result. They can be combined with `Pageable`; the `Top`/`First` limit sets an upper cap on results, while `Pageable` can request a smaller portion within that limit.

Since Spring Data 3.2, `Limit` is a dedicated parameter type for capping result counts:

~~~java
import org.springframework.data.domain.Limit;

List<Product> findByActiveTrue(Limit limit);

// Call:
List<Product> firstTen = productRepository.findByActiveTrue(
    Limit.of(10)
);
~~~

`Limit.unlimited()` represents no limit. Do not combine `Limit` with `First` or `Top` in the same query method; choose one way to specify the limit. In versions prior to 3.2, use `First` or `Top` instead of `Limit`.

## 6. Return Type Changes Across Spring Data Versions

A major change introduced in Spring Data 3.0 was the addition of List-returning repository interfaces, alongside clearer separation between pagination and CRUD interfaces.

| Version | Relevant Repository Contracts | Common Impact |
|---|---|---|
| Spring Data 2.x | `KeyValueRepository` extends `PagingAndSortingRepository`, which extends `CrudRepository` | Core multi-result methods typically return `Iterable`; `findAll(Pageable)` returns `Page` |
| Spring Data 3.0+ | Introduces `ListCrudRepository` and `ListPagingAndSortingRepository`; `PagingAndSortingRepository` no longer extends CRUD automatically | `KeyValueRepository` combines the List interfaces to return `List` for list operations; when composing interfaces manually, CRUD must also be declared if needed |
| Spring Data 3.2+ | Adds `Limit` type for query methods | Limits can be passed via `Limit.of(n)` or `Limit.unlimited()` |
| Spring Data 4.x | Continues using List interfaces and newer query infrastructure | Check exact return types and scrolling features per module/adapter |

In Spring Data KeyValue 2.7, `KeyValueRepository<T, ID>` extends `PagingAndSortingRepository<T, ID>`; thus it inherits CRUD operations via inheritance and returns `Iterable` on traditional list APIs.

From Spring Data 3.x onward, `KeyValueRepository` extends `ListCrudRepository<T, ID>` and `ListPagingAndSortingRepository<T, ID>`. APIs such as `findAll()`, `findAllById(...)`, and `findAll(Sort)` return `List`. `findAll(Pageable)` still returns `Page`, because `ListPagingAndSortingRepository` only changes return types on list-returning methods where `List` applies.

If you define a custom repository extending only `PagingAndSortingRepository` on Spring Data 3.0+, that repository will not automatically have `save`, `findById`, and `delete` methods. When both groups of functionality are needed, also extend `CrudRepository` or `ListCrudRepository`. The standard `KeyValueRepository` already combines these interface groups.

Example of manually composed interfaces for Spring Data 3.x and later:

~~~java
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends ListCrudRepository<Product, String>,
                PagingAndSortingRepository<Product, String> {
}
~~~

Do not copy this pattern when you can simply extend `KeyValueRepository` directly. The example only illustrates how to combine the two capability groups when choosing repository contracts manually.

## 7. Return Types to Verify Per Store

Spring Data Commons defines many general-purpose return types, but documentation requires verifying the store-specific support matrix. For Spring Data KeyValue, distinguish the following groups:

| Type | Usage | Notes for KeyValue/Map |
|---|---|---|
| Entity or `Optional<T>` | Single result | Fits unique queries; multiple results cause an error |
| `List<T>`, `Iterable<T>`, `Collection<T>` | Multiple results | Fits synchronous operations; may materialize all data |
| `Page<T>` | Page with total count | Requires Pageable and count capability |
| `Slice<T>` | Page without total count | Requires Pageable and next-element detection |
| `Stream<T>` | Streamed result processing | Use only when supported by module/store; close stream via try-with-resources |
| `Streamable<T>` | Wrapper over a result set | Does not guarantee lazy reading from Map |
| `Future<T>`, `CompletableFuture<T>` | Asynchronous query | Requires `@Async` and Spring asynchronous execution configuration |
| `Mono<T>`, `Flux<T>` | Reactive query | Requires reactive repository and store; synchronous Map KeyValue does not become reactive automatically |
| `Window<T>` | Scrolling result traversal | Use only if the module/adapter implements the corresponding scroll query |

Do not pick `Stream<T>` just to avoid loading large amounts of data onto the heap if the Map adapter already builds a list or scans the entire Map before returning results. Similarly, do not use `Flux<T>` on a synchronous repository expecting backpressure or non-blocking I/O.

Wrappers such as `Page`, `Slice`, `Stream`, and reactive types are repository-layer contracts. Actual effectiveness depends on whether the adapter can execute queries in that manner.

## 8. Performance Limitations of Pagination in Map Stores

Pagination limits how many elements are returned to the caller, but it does not automatically create indexes. With a Map-backed store:

- **Reading large lists:** `findAll()` may materialize many entities in memory.
- **Sorting:** the engine may need to scan and sort elements in the keyspace.
- **Page:** beyond fetching page content, it may also need to count total elements.
- **Large offsets:** to reach a distant page, the engine may have to skip many entries before building the result.
- **Stream:** unless the adapter has a cursor or dedicated lazy mechanism, a `Stream` return type does not reduce the amount of data read into memory.

For small datasets or learning purposes, a Map store is convenient and simple. As data grows, measure query latency, keyspace element count, and heap usage. If the application requires efficient pagination on large datasets, choose an adapter/store with suitable indexes, cursors, or query mechanisms.

## 9. Invalid Parameter Combinations

Certain special parameters should not appear together:

| Combination | Reason |
|---|---|
| `Pageable` and `Sort` | Pageable already carries Sort |
| `Pageable` and `Limit` | Pageable already carries page size limit |
| `Limit` and `Top/First` | Two mechanisms describing the same result limit |
| Multiple `Pageable`/`Sort`/`Limit` parameters in one method | A query method accepts only one parameter for each special role |

These parameters must be non-null. When you want to omit a specific limit or sort, use `Pageable.unpaged()`, `Sort.unsorted()`, or `Limit.unlimited()` if your version supports the `Limit` type.

## 10. Testing Return Types and Pagination

Do not check only query content; verify metadata and returned element counts as well:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;

class ProductRepositoryTest {

    private ProductRepository products;

    @Test
    void returnsPageWithExpectedContentAndTotal() {
        products.save(new Product("p-1", "Keyboard", true));
        products.save(new Product("p-2", "Mouse", true));
        products.save(new Product("p-3", "Monitor", false));

        Page<Product> page = products.findAll(
            PageRequest.of(0, 2)
        );

        assertThat(page.getContent()).hasSize(2);
        assertThat(page.getTotalElements()).isEqualTo(3);
        assertThat(page.getTotalPages()).isEqualTo(2);
    }
}
~~~

This example assumes the repository is configured with an adapter that supports pagination. When writing tests for derived queries, include both matching and non-matching data to verify that `Page`/`Slice` contains only matching results. Also test the last page, empty pages, sorting, and limits.

Checks to include:

1. `findAll(Pageable)` returns the expected page content and totals.
2. `findBy...(Pageable)` applies filter conditions before pagination.
3. `Slice` reports `hasNext()` accurately.
4. `List` with `Pageable` returns only the requested slice of data.
5. `Sort` orders by the expected properties and directions.
6. `Top`/`First` and `Limit` do not exceed the cap.
7. Unsupported return types are caught during repository creation or test execution.

## 11. Version-Based API Selection Checklist

- [ ] Check which release train your Spring Data KeyValue and Spring Data Commons dependencies belong to.
- [ ] Determine whether the repository extends `KeyValueRepository`, `CrudRepository`, or custom fragments.
- [ ] For Spring Data 2.x, remember that traditional collection APIs typically return `Iterable`.
- [ ] For Spring Data 3.0+, review the List APIs from `ListCrudRepository` and `ListPagingAndSortingRepository`.
- [ ] Use `Page<T>` when total counts are needed; use `Slice<T>` when you only need to know if a next page exists.
- [ ] Use `Limit` from Spring Data 3.2 onward; use `Top`/`First` when compatibility with older versions is needed.
- [ ] Confirm that QueryCreator/QueryEngine and the adapter support `Sort`, `Pageable`, and the intended return type.
- [ ] Do not assume `Stream`, `Window`, or reactive types are supported on a Map store.
- [ ] Measure performance when keyspaces are large and sorting, counting, or high offsets are used.
- [ ] Write tests verifying content, metadata, and result limits.

Choosing return types aligned with the version and adapter capabilities lets the repository clearly express the level of detail callers need. `Page` supplies totals, `Slice` supports incremental traversal, and `List` keeps bounded result sets simple; streaming and reactive types should only be used when the store genuinely supports the corresponding execution model.

## References

- [Spring Data KeyValue — Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — Defining Query Methods](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-methods-details.html)
- [Spring Data KeyValue — Repository Query Return Types](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-return-types-reference.html)
- [KeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/KeyValueRepository.html)
- [Announcing ListCrudRepository & Friends for Spring Data 3.0](https://spring.io/blog/2022/02/22/announcing-listcrudrepository-friends-for-spring-data-3-0/)
- [Limit API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/domain/Limit.html)
