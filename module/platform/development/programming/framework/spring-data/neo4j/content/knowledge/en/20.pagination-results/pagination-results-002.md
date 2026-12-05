# Pageable, PageRequest, and Sort in derived queries

When a Spring Data Neo4j application needs to display a list of products, employees, or orders page by page, it should not load all results and slice the list in memory. Spring Data provides `Pageable`, `PageRequest`, and `Sort` to pass pagination and sorting requirements directly into repository methods. With derived queries, SDN can apply this information when building the Cypher query.

The three concepts play different roles: `Pageable` describes the page and page size, `PageRequest` is a way to construct a `Pageable` object, and `Sort` describes result ordering. Choosing the right return type (`Page`, `Slice`, or `List`) helps balance the metadata needed by the UI against query cost.

## 1. Why paginate at the repository layer?

Suppose a system has hundreds of thousands of products. A screen only needs to display 20 products at a time. If the repository returns the entire list, the application must transfer and hold far more data than the UI needs.

Pagination limits the number of results fetched in a single query. With Neo4j, SDN can embed the corresponding limit and starting position into the generated query. The application receives only the subset of data required for the current page.

Key benefits:

- Reduces the number of nodes returned per repository call.
- Reduces data transferred from Neo4j to the application.
- Enables page-based navigation in APIs and UIs.
- Allows choosing a deterministic and repeatable order across queries.
- Avoids loading all results into memory when only a portion is needed.

Pagination does not make an inherently unselective query efficient in every case. It needs to be combined with appropriate filter conditions, indexes, and sort orders.

## 2. Declaring Pageable in a repository method

`Pageable` resides in the `org.springframework.data.domain` package. You can add a `Pageable` parameter to a derived query method to receive the page and page size from the caller:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ProductRepository extends Neo4jRepository<Product, String> {

    Page<Product> findByStatus(String status, Pageable pageable);
}
```

The method name `findByStatus` instructs SDN to find `Product` nodes whose `status` property matches the passed value. `Pageable` instructs the repository to return only the subset of results belonging to the selected page.

`Pageable` is an interface describing a pagination request. In typical applications, you do not need to implement this interface yourself; create instances using `PageRequest`.

## 3. Creating page requests with PageRequest

`PageRequest` is the standard implementation of `Pageable`. The `PageRequest.of(page, size)` method takes a page index and the maximum number of elements per page:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable pageable = PageRequest.of(0, 20);
Page<Product> result = productRepository.findByStatus("ACTIVE", pageable);
```

Key points to remember:

- Page indices start at `0`; `PageRequest.of(0, 20)` is the first page.
- `PageRequest.of(1, 20)` is the second page.
- `size` is the maximum number of elements desired in a single page.
- `page` must be non-negative and `size` must be greater than `0`.

For example, with `size = 20`, the third page has an offset corresponding to the first 40 elements. The application does not need to compute the offset manually when using `PageRequest`; Spring Data handles that information.

You can create a `PageRequest` with sorting in the same call:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Direction.DESC, "name")
);
```

Do not pass `null` for a `Pageable` parameter. If a use case genuinely does not need pagination, use `Pageable.unpaged()` instead of null.

## 4. Sorting with Sort

`Sort` describes result ordering by one or more properties. You can create ascending or descending sorting:

```java
import org.springframework.data.domain.Sort;

Sort ascendingByName = Sort.by("name").ascending();
Sort descendingByPrice = Sort.by(Sort.Direction.DESC, "priceMinor");
```

In derived queries, you can pass `Sort` directly if you only need sorting without pagination:

```java
import java.util.List;
import org.springframework.data.domain.Sort;

List<Product> findByStatus(String status, Sort sort);
```

Calling the method:

```java
List<Product> products = productRepository.findByStatus(
        "ACTIVE",
        Sort.by("name").ascending()
);
```

Property names in `Sort` must correspond to mapped properties on the entity, such as `name` or `priceMinor`. Do not arbitrarily use SQL relational table column names or display names that do not exist on the entity.

### Sorting by multiple properties

When multiple nodes share the same value for the first property, you can add secondary criteria to make the ordering deterministic:

```java
Sort sort = Sort.by(Sort.Order.asc("status"))
        .and(Sort.by(Sort.Order.desc("createdAt")))
        .and(Sort.by(Sort.Order.asc("sku")));
```

The order above sorts by `status` ascending, then `createdAt` descending, and finally `sku` ascending. The last property should have a stable distinguishing value, typically a business identifier or an ID suited to the model.

Multi-criteria sorting is very helpful for pagination: if multiple nodes share the same primary sort value, secondary criteria prevent non-deterministic ordering across queries.

## 5. Combining PageRequest and Sort

`PageRequest` can accept `Sort` as its third argument:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.desc("createdAt"))
                .and(Sort.by(Sort.Order.asc("orderId")))
);

Page<PurchaseOrder> page = orderRepository.findByStatus("OPEN", pageable);
```

In this example, each page has at most 20 orders. Newer orders come first; if creation timestamps match, `orderId` is used as the tie-breaker.

`Pageable` already includes `Sort` information, so do not pass a separate `Sort` parameter alongside `Pageable` on the same method. Similarly, `Pageable` already defines the element limit, so do not combine it with a `Limit` parameter in the same query method.

## 6. How do Page, Slice, and List differ?

Spring Data supports multiple result types for methods with `Pageable`. Choose based on the metadata the application actually needs.

| Return type | Available information | Cost and usage |
|---|---|---|
| `Page<T>` | Page content, total elements, total pages | Requires a count query to determine the total; suitable when the UI needs page counts |
| `Slice<T>` | Slice content and whether a next page exists | Does not need total count across all results; suitable for "Show more" buttons or infinite scroll |
| `List<T>` | Only the elements in the requested page range | Does not build Page metadata and does not run a count query just for totals |

### Using Page when total page count is needed

```java
Page<Product> findByStatus(String status, Pageable pageable);
```

A `Page` provides information such as:

```java
page.getContent();       // List of elements on the current page
page.getNumber();        // Zero-based page index
page.getSize();          // Requested page size
page.getTotalElements(); // Total elements matching the condition
page.getTotalPages();    // Total number of pages
page.hasNext();          // Whether a next page exists
page.isFirst();          // Whether this is the first page
```

To compute `totalElements` and `totalPages`, Spring Data must run a count query. For derived queries, the count query is normally inferred from the main query conditions. On large graphs or complex filter criteria, this count operation can incur significant cost.

### Using Slice when you only need to know if more data exists

```java
import org.springframework.data.domain.Slice;

Slice<Product> readByStatus(String status, Pageable pageable);
```

`Slice` indicates whether a next slice of results exists without providing total elements or total pages. The infrastructure typically reads one extra element beyond the page size to determine `hasNext()`.

This is the right choice for a "Load more" UI or sequential data traversal flows that do not need to display "Page 3 of 18".

### Using List when only the data slice is needed

```java
import java.util.List;

List<Product> findAllByStatus(String status, Pageable pageable);
```

With `List`, the repository returns only the elements within the page range. The application does not receive `Page` metadata and does not need a count query just to compute totals. If the UI needs the total page count, choose `Page`.

## 7. Complete example with derived queries

Suppose a product entity has the properties `sku`, `name`, `status`, `priceMinor`, and `createdAt`:

```java
import java.time.LocalDateTime;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String sku;

    private String name;
    private String status;
    private long priceMinor;
    private LocalDateTime createdAt;

    protected Product() {
    }
}
```

The repository provides multiple return options:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ProductRepository extends Neo4jRepository<Product, String> {

    Page<Product> findByStatus(String status, Pageable pageable);

    Slice<Product> readByStatus(String status, Pageable pageable);

    List<Product> findAllByStatus(String status, Pageable pageable);

    List<Product> findByStatus(String status, Sort sort);
}
```

The methods share the same filter condition but serve different result requirements. The application chooses the method suited to each screen or workflow.

Example calling the repository to fetch the first page of 20 active products, sorted by newest creation timestamp:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.desc("createdAt"))
                .and(Sort.by(Sort.Order.asc("sku")))
);

Page<Product> products = productRepository.findByStatus("ACTIVE", pageable);
```

If you only need to continue browsing:

```java
Slice<Product> products = productRepository.readByStatus("ACTIVE", pageable);

if (products.hasNext()) {
    Pageable nextPage = products.nextPageable();
    // Call the repository with nextPage when the user requests more items.
}
```

## 8. Handling pagination parameters from an API

Spring MVC can automatically bind request parameters into a `Pageable` when the application has appropriate Spring Data Web configuration. Example request:

```text
GET /products?status=ACTIVE&page=0&size=20&sort=createdAt,desc&sort=sku,asc
```

The controller can accept `Pageable`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {

    private final ProductRepository products;

    public ProductController(ProductRepository products) {
        this.products = products;
    }

    @GetMapping("/products")
    public Page<Product> findProducts(
            @RequestParam String status,
            Pageable pageable) {
        return products.findByStatus(status, pageable);
    }
}
```

Commonly used parameters:

- `page`: page index, starting from `0`.
- `size`: maximum number of elements in a page.
- `sort`: property and sort direction; can be passed multiple times to form multiple criteria.

Do not accept an unbounded `size` from clients. Set a default size and a maximum cap at the API layer or resolver configuration. For `sort`, allowlist supported properties instead of accepting arbitrary strings sent by clients.

## 9. Deterministic sorting and avoiding duplicate or skipped results

Offset-based pagination can produce unstable results if the ordering is non-deterministic. For example, many products share the same `createdAt`; if you only sort by `createdAt`, the database may return nodes with the same timestamp in different orders across two calls.

Add a secondary criterion with a stable distinguishing value:

```java
Sort sort = Sort.by(Sort.Order.desc("createdAt"))
        .and(Sort.by(Sort.Order.asc("sku")));
```

Deterministic ordering reduces the risk of a node appearing on two pages or being skipped when data has not changed. However, when new records are inserted or deleted between two calls, offsets can still shift. This is an inherent characteristic of offset pagination.

For very large or rapidly changing datasets, consider designing cursor/keyset queries based on sort keys instead of increasing offsets without bound. The exact implementation must fit the Spring Data Neo4j version and query model of the application.

## 10. Performance and limitations of pagination

Pagination limits the number of returned rows, but it does not guarantee every page has the same cost.

- `Page` may require an additional count query to compute the total element count.
- Large offsets can be time-consuming because the database still has to process results before the starting position.
- Sorting by a property without a suitable index may require processing large amounts of data.
- Filter conditions should use appropriate labels and properties, combined with indexes or constraints where needed.
- Excessively large page sizes increase data transfer and application memory usage.

Use `EXPLAIN` or `PROFILE` to evaluate generated queries when investigating performance. For `Page`, inspect the cost of the count query as well, not just the content query.

## 11. Parameter combinations to avoid

`Pageable` already contains page, size, and sort. Therefore, do not declare an additional `Sort` or `Limit` as a separate special parameter in the same method:

```java
// Invalid: Pageable already contains Sort.
Page<Product> findByStatus(String status, Pageable pageable, Sort sort);

// Invalid: Pageable already defines the result limit.
List<Product> findByStatus(String status, Pageable pageable, Limit limit);
```

If you only need sorting, pass `Sort`. If you need both paging and sorting, pass `Pageable`. If you only need a fixed result limit, consider `Top` or `First` in the method name depending on the use case.

When you do not want sorting, pass `Sort.unsorted()`. When you do not want pagination, pass `Pageable.unpaged()`. These special parameters should not be `null`.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using 1-based page indices | Fetches the wrong page because Spring Data uses 0-based indexing | Convert API page numbers to zero-based indices |
| Setting `size` to `0` or negative | Invalid `PageRequest` | Validate size > `0` and enforce a maximum cap |
| Using `Page` when total count is not needed | Triggers an unnecessary count query | Use `Slice` or `List` |
| Using `List` when the UI needs total pages | Missing total count metadata | Use `Page` |
| Sorting by a property not on the entity | Query may fail or fail to sort as intended | Use a mapped property and verify the exact name |
| Sorting by a property with many duplicate values | Order across pages may be unstable | Add a unique and stable secondary criterion |
| Combining `Pageable` with a separate `Sort` | Duplicate special parameter | Put Sort inside `PageRequest` |
| Allowing clients to send arbitrary page sizes | Can trigger overly large queries | Configure default and maximum size limits |
| Using very large offsets on a large graph | Query time increases | Consider cursor/keyset and measure with `PROFILE` |

## 13. Hands-on exercise

Create a repository to search for products by status:

```java
public interface ProductRepository extends Neo4jRepository<Product, String> {
    Page<Product> findByStatus(String status, Pageable pageable);
    Slice<Product> readByStatus(String status, Pageable pageable);
    List<Product> findAllByStatus(String status, Pageable pageable);
    List<Product> findByStatus(String status, Sort sort);
}
```

Complete the following tasks:

1. Call `findByStatus` with `PageRequest.of(0, 10)` and inspect the `Page` content and metadata.
2. Fetch the second page with `PageRequest.of(1, 10)` and verify the page index.
3. Add `Sort` by `createdAt` descending and `sku` ascending.
4. Call `readByStatus` and check `hasNext()` without requiring total pages.
5. Call `findAllByStatus` with `Pageable` and compare the result with `Page`.
6. Use the method accepting only `Sort` to fetch all results in the requested order.
7. Try `PageRequest.of(0, 0)` and explain why the page size is invalid.
8. Use `PROFILE` to compare the page-fetching query with the `Page` count query on a test dataset.

After the exercise, you should be able to explain the roles of `Pageable`, `PageRequest`, and `Sort`, the differences among `Page`, `Slice`, and `List`, and why a secondary sort criterion makes paginated results more deterministic.

## Conclusion

With Spring Data Neo4j derived queries, add `Pageable` to pass page and size, create requests with `PageRequest`, and use `Sort` to define result ordering. Choose `Page` when total elements and page count are needed, `Slice` when you only need to know if more data exists, or `List` when you only need the content slice. Use deterministic sort ordering, cap page sizes from the API, and watch out for count query costs and large offsets so pagination performs well on large graphs.
