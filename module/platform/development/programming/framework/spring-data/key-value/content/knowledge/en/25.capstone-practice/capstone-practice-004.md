# Building Dynamic Filters Combined with Sorting and Pagination

A product listing screen often requires multiple optional search conditions: name containing a keyword, belonging to a category, falling within a price range, and having a certain status. Users also want to sort by name or price and browse results page by page. Creating a separate repository method for every combination of conditions causes the method count to grow rapidly and becomes hard to maintain.

In this practice exercise, we build a dynamic search API with Spring Data KeyValue. A ProductFilter holds the optional criteria; a custom repository fragment reads the entity set, applies the filter, sorts by an allowed list of properties, and returns a Page<Product>. The example uses MapKeyValueAdapter, so filtering and sorting run in memory. This approach clarifies the processing order and pagination contract; for large datasets, these operations should be pushed down to a backend with appropriate query/index support.

## 1. Problem Statement and Processing Order

Suppose a product management page needs to support:

- Product name contains a string, case-insensitive.
- Category equals a specific value.
- Minimum and maximum price, both boundaries inclusive.
- Active or inactive status.
- Sorting by one or more properties.
- Pagination by page number and page size.

The processing order must be:

~~~text
Product set in keyspace
          |
          v
    Apply filter
          |
          v
    Sort results
          |
          v
   Compute total count
          |
          v
  Slice page by offset
          |
          v
     Page<Product>
~~~

Do not paginate first and filter afterward. If you fetch the first 20 entities and then filter, the page may be missing items even though matching entities exist later in the dataset. Likewise, do not sort each page individually because the global ordering will be wrong.

With this exercise's implementation, we iterate over all entities provided by the adapter, filter matching entities, sort the results, and only then slice the page. The Page's total element count must be the number of entities after filtering and before pagination.

## 2. Product Model and Repository

The entity has an ID, name, category, price, and active status:

~~~java
package com.example.keyvalue.product;

import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private BigDecimal price;
    private boolean active;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            String category,
            BigDecimal price,
            boolean active) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.price = price;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

The repository inherits standard operations and a search fragment:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String>, ProductSearchRepository {
}
~~~

KeyValueRepository<Product, String> provides common repository operations. ProductSearchRepository declares the dynamic search API specific to the product domain.

## 3. Creating ProductFilter with Optional Criteria

Avoid passing a long list of discrete parameters into the repository. Group related criteria into a single data type:

~~~java
package com.example.keyvalue.product;

import java.math.BigDecimal;

public record ProductFilter(
        String nameContains,
        String category,
        BigDecimal minPrice,
        BigDecimal maxPrice,
        Boolean active) {

    public ProductFilter {
        nameContains = normalize(nameContains);
        category = normalize(category);

        if (minPrice != null && minPrice.signum() < 0) {
            throw new IllegalArgumentException(
                    "minPrice must not be negative");
        }

        if (maxPrice != null && maxPrice.signum() < 0) {
            throw new IllegalArgumentException(
                    "maxPrice must not be negative");
        }

        if (minPrice != null && maxPrice != null
                && minPrice.compareTo(maxPrice) > 0) {
            throw new IllegalArgumentException(
                    "minPrice must not exceed maxPrice");
        }
    }

    private static String normalize(String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        return value.trim();
    }

    public static ProductFilter all() {
        return new ProductFilter(null, null, null, null, null);
    }
}
~~~

Filter conventions:

| Field | When null or blank | When present |
|---|---|---|
| nameContains | Skip name condition | Name contains string, case-insensitive |
| category | Skip category condition | Exact match, case-insensitive |
| minPrice | No lower price bound | Price must be greater than or equal to value |
| maxPrice | No upper price bound | Price must be less than or equal to value |
| active | Accept both statuses | Only take matching status |

Use Boolean instead of boolean in the filter to distinguish "do not filter by status" from "only inactive products". For prices, use BigDecimal and compareTo to compare by decimal value.

Validating minPrice and maxPrice upon filter construction rejects invalid requests before touching the store.

## 4. Declaring the Custom Repository Fragment

Create an interface for the search capability:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface ProductSearchRepository {

    Page<Product> search(ProductFilter filter, Pageable pageable);
}
~~~

The API accepts two inputs:

- ProductFilter: dynamic filter criteria.
- Pageable: requested page and sorting information.

The result is Page<Product>, containing the current page's content, total elements after filtering, total pages, and page metadata.

## 5. Implementing Filtering, Sorting, and Pagination

The implementation uses KeyValueOperations to retrieve entities by domain type:

~~~java
package com.example.keyvalue.product;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class ProductSearchRepositoryImpl
        implements ProductSearchRepository {

    private static final int MAX_PAGE_SIZE = 100;

    private final KeyValueOperations operations;

    public ProductSearchRepositoryImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public Page<Product> search(ProductFilter filter, Pageable pageable) {
        Objects.requireNonNull(filter, "filter must not be null");
        Objects.requireNonNull(pageable, "pageable must not be null");

        if (!pageable.isPaged()) {
            throw new IllegalArgumentException(
                    "A paged request is required");
        }

        if (pageable.getPageSize() < 1
                || pageable.getPageSize() > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException(
                    "Page size must be between 1 and " + MAX_PAGE_SIZE);
        }

        List<Product> filtered = new ArrayList<>();

        operations.findAll(Product.class).forEach(product -> {
            if (matches(product, filter)) {
                filtered.add(product);
            }
        });

        filtered.sort(comparatorFor(pageable.getSort()));

        long offset = pageable.getOffset();
        int fromIndex = (int) Math.min(offset, filtered.size());
        int remaining = filtered.size() - fromIndex;
        int pageLength = Math.min(pageable.getPageSize(), remaining);
        int toIndex = fromIndex + pageLength;

        List<Product> content =
                new ArrayList<>(filtered.subList(fromIndex, toIndex));

        return new PageImpl<>(content, pageable, filtered.size());
    }

    private static boolean matches(Product product, ProductFilter filter) {
        if (filter.nameContains() != null) {
            String name = product.getName();
            if (name == null || !name.toLowerCase(Locale.ROOT)
                    .contains(filter.nameContains().toLowerCase(Locale.ROOT))) {
                return false;
            }
        }

        if (filter.category() != null) {
            String category = product.getCategory();
            if (category == null
                    || !category.equalsIgnoreCase(filter.category())) {
                return false;
            }
        }

        BigDecimal price = product.getPrice();

        if (filter.minPrice() != null
                && (price == null
                    || price.compareTo(filter.minPrice()) < 0)) {
            return false;
        }

        if (filter.maxPrice() != null
                && (price == null
                    || price.compareTo(filter.maxPrice()) > 0)) {
            return false;
        }

        return filter.active() == null
                || product.isActive() == filter.active();
    }

    private static Comparator<Product> comparatorFor(Sort sort) {
        Comparator<Product> result = null;

        for (Sort.Order order : sort) {
            String property = order.getProperty();

            if (order.isIgnoreCase()
                    && !List.of("id", "name", "category").contains(property)) {
                throw new IllegalArgumentException(
                        "ignoreCase is only supported for text properties");
            }

            Comparator<Product> next = switch (property) {
                case "id" -> Comparator.comparing(
                        product -> normalizeForSort(
                                product.getId(), order.isIgnoreCase()),
                        valueComparator(order));
                case "name" -> Comparator.comparing(
                        product -> normalizeForSort(
                                product.getName(), order.isIgnoreCase()),
                        valueComparator(order));
                case "category" -> Comparator.comparing(
                        product -> normalizeForSort(
                                product.getCategory(), order.isIgnoreCase()),
                        valueComparator(order));
                case "price" -> Comparator.comparing(
                        Product::getPrice, valueComparator(order));
                case "active" -> Comparator.comparing(
                        Product::isActive, valueComparator(order));
                default -> throw new IllegalArgumentException(
                        "Unsupported sort property: " + property);
            };

            result = result == null ? next : result.thenComparing(next);
        }

        if (result == null) {
            return Comparator.comparing(Product::getId);
        }

        // ID is the tie-breaker so page order remains deterministic when sort fields are equal.
        return result.thenComparing(Product::getId);
    }

    private static String normalizeForSort(
            String value, boolean ignoreCase) {
        if (value == null || !ignoreCase) {
            return value;
        }
        return value.toLowerCase(Locale.ROOT);
    }

    private static <T extends Comparable<? super T>>
    Comparator<T> valueComparator(Sort.Order order) {

        Comparator<T> values = order.isAscending()
                ? Comparator.naturalOrder()
                : Comparator.reverseOrder();

        return switch (order.getNullHandling()) {
            case NULLS_FIRST -> Comparator.nullsFirst(values);
            case NULLS_LAST, NATIVE -> Comparator.nullsLast(values);
        };
    }
}
~~~

The name ProductSearchRepositoryImpl follows the convention for pairing an implementation with the ProductSearchRepository fragment interface. Spring Data merges this fragment into the repository proxy when repository scanning discovers the matching package and implementation.

### 5.1. Filtering Before Pagination

operations.findAll(Product.class) returns the products in the keyspace resolved for Product. The implementation iterates over that set and adds only entities satisfying all conditions to the filtered list.

Conditions are combined with AND:

~~~text
matches(product) =
    nameMatches
    AND categoryMatches
    AND minPriceMatches
    AND maxPriceMatches
    AND activeMatches
~~~

Null conditions are skipped. If the filter specifies both name and category, a product must satisfy both. If no conditions are specified, all products in the keyspace are included before sorting.

### 5.2. Sorting by Allowlist

The implementation accepts only these properties:

| Sort property | Comparison type |
|---|---|
| id | String |
| name | String |
| category | String |
| price | BigDecimal |
| active | Boolean |

Other properties are rejected with IllegalArgumentException. Do not pass arbitrary property names from HTTP requests into reflection or expressions. An allowlist gives the API a clear contract and prevents callers from requesting sorts on unexpected internal fields.

Sort can contain multiple Orders. Example:

~~~java
Sort sort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price")
);
~~~

Results are sorted by category ascending; within the same category, price descending. If all requested criteria are equal, ascending ID is added as a tie-breaker so ordering stays stable across page fetches.

Example using Sort.Order.ignoreCase():

~~~java
Sort sort = Sort.by(
        Sort.Order.asc("name").ignoreCase(),
        Sort.Order.asc("id")
);
~~~

In the implementation, NATIVE null handling defaults to nulls last; NULLS_FIRST is honored. If the API needs different null rules, change the comparator helper and add dedicated tests.

### 5.3. Slicing the Page After Filtering and Sorting

Pageable.getOffset() returns a long. The implementation compares the offset against the actual element count before converting to an int index, so an offset larger than the result set does not cause an out-of-bounds access.

PageImpl takes:

- The list of content for the current page.
- Pageable containing the page number, page size, and sort.
- Total entity count after filtering, before slicing.

Therefore, getTotalElements() reflects the number of results matching the filter, not just the number of elements in the current page.

## 6. Calling the Repository

Example: find active products in the hardware category, with name containing key, price from 500 to 1,500. Request the first page with one product, sorted by price descending:

~~~java
ProductFilter filter = new ProductFilter(
        "key",
        "hardware",
        new BigDecimal("500"),
        new BigDecimal("1500"),
        true
);

Pageable pageable = PageRequest.of(
        0,
        1,
        Sort.by(Sort.Order.desc("price"))
);

Page<Product> page = productRepository.search(filter, pageable);
~~~

If two products match the criteria, page contains the higher-priced product, getTotalElements() is 2, and getTotalPages() is 2. Fetch the next page with:

~~~java
Pageable nextPage = PageRequest.of(
        1,
        1,
        Sort.by(Sort.Order.desc("price"))
);

Page<Product> second = productRepository.search(filter, nextPage);
~~~

Keep the filter and sort consistent across pages. Changing the sort or filter while paging alters the result set and offset positions.

## 7. Building a Safe Pageable from API Parameters

An endpoint may receive page, size, sortBy, and direction. Do not pass an unvalidated sortBy string directly into the repository:

~~~java
import java.util.Set;

private static final int MAX_PAGE_SIZE = 100;
private static final Set<String> ALLOWED_SORTS =
        Set.of("id", "name", "category", "price", "active");

Pageable toPageable(int page, int size, String sortBy, String direction) {
    if (page < 0) {
        throw new IllegalArgumentException("page must not be negative");
    }

    if (size < 1 || size > MAX_PAGE_SIZE) {
        throw new IllegalArgumentException(
                "size must be between 1 and " + MAX_PAGE_SIZE);
    }

    if (sortBy == null || sortBy.isBlank()) {
        throw new IllegalArgumentException("sortBy must not be blank");
    }

    if (!ALLOWED_SORTS.contains(sortBy)) {
        throw new IllegalArgumentException("Unsupported sort property: " + sortBy);
    }

    if (!"asc".equalsIgnoreCase(direction)
            && !"desc".equalsIgnoreCase(direction)) {
        throw new IllegalArgumentException("direction must be asc or desc");
    }

    Sort.Order order = "desc".equalsIgnoreCase(direction)
            ? Sort.Order.desc(sortBy)
            : Sort.Order.asc(sortBy);

    return PageRequest.of(page, size, Sort.by(order));
}
~~~

The repository fragment still performs a final allowlist check. At the HTTP layer, validate sortBy and direction to return clear request errors; at the repository layer, validation protects the contract even when the caller is not a controller.

If the API allows multi-field sorting, accept a bounded list of criteria and convert each validated criterion into a Sort.Order. Do not accept arbitrary field names from callers.

A service can orchestrate this:

~~~java
public Page<Product> search(
        ProductFilter filter,
        int page,
        int size,
        String sortBy,
        String direction) {

    Pageable pageable =
            toPageable(page, size, sortBy, direction);

    return productRepository.search(filter, pageable);
}
~~~

In a real application, use a dedicated validation exception or Bean Validation to map input errors to HTTP 400.

## 8. Testing with Sample Data

Prepare a fixture containing both matching and non-matching entities:

~~~java
private List<Product> sampleProducts() {
    return List.of(
            new Product(
                    "P-100", "Keyboard", "hardware",
                    new BigDecimal("1200"), true),
            new Product(
                    "P-200", "Mouse", "hardware",
                    new BigDecimal("500"), true),
            new Product(
                    "P-300", "Monitor", "display",
                    new BigDecimal("4000"), true),
            new Product(
                    "P-400", "Keycap", "hardware",
                    new BigDecimal("300"), false)
    );
}
~~~

Repository integration test:

~~~java
package com.example.keyvalue.product;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

@SpringBootTest
class ProductSearchRepositoryTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void setUp() {
        products.deleteAll();
        products.saveAll(sampleProducts());
    }

    @Test
    void filtersThenSortsThenPaginates() {
        ProductFilter filter = new ProductFilter(
                "e",
                "hardware",
                new BigDecimal("500"),
                new BigDecimal("1500"),
                true
        );

        Page<Product> first = products.search(
                filter,
                PageRequest.of(
                        0, 1, Sort.by(Sort.Order.desc("price"))));

        assertThat(first.getContent())
                .extracting(Product::getId)
                .containsExactly("P-100");
        assertThat(first.getTotalElements()).isEqualTo(2);
        assertThat(first.getTotalPages()).isEqualTo(2);

        Page<Product> second = products.search(
                filter,
                PageRequest.of(
                        1, 1, Sort.by(Sort.Order.desc("price"))));

        assertThat(second.getContent())
                .extracting(Product::getId)
                .containsExactly("P-200");
        assertThat(second.getTotalElements()).isEqualTo(2);
    }

    @Test
    void rejectsUnknownSortProperty() {
        assertThatThrownBy(() -> products.search(
                ProductFilter.all(),
                PageRequest.of(0, 10, Sort.by("internalField"))))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("Unsupported sort property");
    }

    @Test
    void returnsEmptyPageWhenOffsetExceedsFilteredResults() {
        Page<Product> page = products.search(
                new ProductFilter(
                        null, "missing", null, null, null),
                PageRequest.of(5, 10));

        assertThat(page.getContent()).isEmpty();
        assertThat(page.getTotalElements()).isZero();
        assertThat(page.getTotalPages()).isZero();
    }

    private List<Product> sampleProducts() {
        return List.of(
                new Product("P-100", "Keyboard", "hardware",
                        new BigDecimal("1200"), true),
                new Product("P-200", "Mouse", "hardware",
                        new BigDecimal("500"), true),
                new Product("P-300", "Monitor", "display",
                        new BigDecimal("4000"), true),
                new Product("P-400", "Keycap", "hardware",
                        new BigDecimal("300"), false)
        );
    }
}
~~~

The first test verifies all three stages. The filter keeps P-100 and P-200; descending price sort puts P-100 first; page size 1 splits the results into two pages. Total elements must remain 2 on both pages.

The second test protects the sort allowlist. The third test confirms that an offset beyond the result count returns an empty page while the total remains accurate.

When using a Spring Boot test context, ensure the repository fragment is discovered and KeyValueOperations uses the same Map store as the repository. Clean the keyspace before each test so fixtures do not depend on execution order.

## 9. Testing Edge Cases

A dynamic filter should have tests for the following cases:

| Case | Expected result |
|---|---|
| All filter fields null | Returns all entities before pagination |
| Name string empty or whitespace only | Normalized to no name filter |
| Only minPrice set | Price greater than or equal to minPrice |
| Only maxPrice set | Price less than or equal to maxPrice |
| minPrice equals maxPrice | Only prices exactly equal to the boundary |
| minPrice greater than maxPrice | Rejects the filter on construction |
| active equals false | Only inactive products |
| Product has null price when filtering by price | Does not match price condition |
| Sort has no criteria | Uses ascending ID |
| Multiple sort criteria | Applied in declared order |
| Equal sort values | ID acts as tie-breaker |
| Page beyond the last page | Empty content, total unchanged |
| Page size exceeds limit | Rejects request |
| Unsupported sort property | Rejects request |

Pay special attention to page boundaries. If there are 21 results and page size is 10, total pages must be 3; the last page contains only one entity. Total pages must never be computed from the element count of the current page alone.

## 10. Why Sort Before Paginating?

Suppose there are six products and page size is 2. If you take the first two entities from the Map and then sort, each page may be locally sorted, but cross-page order is not guaranteed:

~~~text
Incorrect:
Map iteration -> take 2 -> sort page 1
              -> take 2 -> sort page 2
              -> take 2 -> sort page 3

Correct:
Map iteration -> filter all -> sort all
                            -> slice page 1/2/3
~~~

Map iteration order is not business order. Always require an explicit Sort or use a stable default order such as ascending ID.

A tie-breaker also matters. If you sort only by price, multiple products with the same price can swap relative positions between queries. When a page boundary falls inside a group of equal prices, entities may be duplicated or skipped across pages if ordering is unstable. Adding ID as the final criterion establishes a total order, provided IDs are unique within the keyspace.

## 11. Complexity and Limitations of the Map Adapter

The illustrative implementation performs all filtering and sorting in the JVM:

- Reading all entities in the keyspace: O(n).
- Filtering each entity: O(n) predicate evaluations.
- Sorting m matching results: typically O(m log m).
- Holding a list of references to matching results: O(m) extra memory beyond the store data.
- Slicing the page: O(p) to build a content list of at most p elements.

Here n is the total number of entities in the keyspace, m is the number of entities matching the filter, and p is the page size. Even when returning only 20 entities, the implementation still inspects all n entities to determine the exact results and total.

This is suitable for:

- Lessons or demos using the Map adapter.
- Small, clearly bounded datasets.
- Internal tools or temporary single-process data.
- Testing filter, sort, and pagination logic.

It is unsuitable when:

- The keyspace holds hundreds of thousands or millions of entities.
- Many concurrent search requests occur.
- Entities have large object graphs.
- Low and predictable latency is required.
- Backend querying/indexing or efficient deep pagination is needed.

If an adapter supports backend filtering, sorting, and limiting, push those operations down to the backend rather than loading every entity into the heap. With a custom adapter, you can implement a dedicated query port to keep the repository contract stable while leveraging indexes or native queries.

Do not assume Pageable automatically makes every adapter read only a single page's worth of elements. Pageable describes the pagination request; execution cost depends on the adapter and query engine.

## 12. Data Consistency Under Concurrent Writes

Page<Product> is constructed from a single in-memory traversal and processing pass. The Map adapter does not provide a snapshot transaction across the entire search operation by default. If another thread adds, deletes, or modifies entities during a search, content and totals may reflect states from different points in time depending on the adapter and object references.

When a client fetches page 0 and later fetches page 1, the data may have changed between the two requests. A tie-breaker keeps ordering stable for an unchanged dataset, but does not create a snapshot across multiple HTTP requests.

If a use case requires consistent snapshots:

- Use a backend with appropriate isolation.
- Attach a version or snapshot token to the result set if the backend supports it.
- Or accept point-in-time/eventual semantics and document them clearly for clients.

With a simple Map adapter, do not promise that multiple pages read across separate requests belong to the same snapshot.

## 13. Common Design Mistakes

### Creating a repository method for every filter combination

The method count grows combinatorially. Use a filter object with optional fields to represent dynamic criteria.

### Using null to represent multiple meanings

A nullable Boolean can represent "no filter", true, and false. Do not replace it with a primitive boolean if all three states are needed.

### Filtering after fetching a page

Pages may miss entities and totals will be wrong. Always filter the full dataset before slicing pages, or use a backend query that supports the full ordering.

### Sorting each page separately

Global ordering breaks. Sort before pagination.

### Omitting a tie-breaker

Entities with equal sort values may shift positions across queries. Add a unique ID as the final sort criterion.

### Accepting arbitrary sort properties

Callers could request unsupported or internal fields. Use an allowlist and enforce it at the repository boundary.

### Concatenating request strings directly into SpEL

Never build query expressions from untrusted input strings. If using a query engine or SpEL, use safe parameter-binding mechanisms supported by the API; otherwise, filter with controlled predicates as shown in this exercise.

### Capping page size only in the controller

Internal callers may invoke the repository directly. The repository fragment must also enforce the page size limit.

### Assuming Pageable guarantees backend pagination

Pageable is only a request. With the Map adapter and this implementation, the entire keyspace is still traversed and sorted in the heap.

## 14. Checklist Before Completing the Capstone

- [ ] Filter object clearly represents optional conditions.
- [ ] Blank strings are normalized to no filter.
- [ ] Price range is validated and uses inclusive bounds.
- [ ] Nullable Boolean distinguishes no filter from false.
- [ ] Repository fragment has a method returning Page<Product>.
- [ ] Implementation uses the exact keyspace of the Product entity.
- [ ] Filter is applied before sorting and pagination.
- [ ] Sort properties are restricted by an allowlist.
- [ ] Multiple sort criteria are supported in order.
- [ ] An ID tie-breaker stabilizes page order.
- [ ] Null sorting rules are defined.
- [ ] Page size is bounded and page number is non-negative.
- [ ] totalElements is the count after filtering and before pagination.
- [ ] Tests cover first page, next page, empty page, and invalid sort.
- [ ] Fixtures are cleaned before each test.
- [ ] Evaluated the full-keyspace scan/sort cost of the Map adapter.
- [ ] Did not treat Pageable as a guarantee that the backend reads only one page.

## 15. Extension Exercises

1. Add createdAfter and createdBefore filters for the product creation date. Should both boundaries be inclusive? State it explicitly in the contract and tests.
2. Add sorting by createdAt while still keeping ID as a tie-breaker.
3. Allow multiple categories in a single request and define OR semantics among categories while other filter groups still combine with AND.
4. Add a mode to return only products with stock value greater than 0.
5. Write a test proving filtering happens before pagination using a fixture where matching entities appear after non-matching ones in default iteration order.
6. Write a test for multiple sort criteria: category ascending, price descending, ID ascending.
7. Measure search latency with 1,000, 10,000, and 100,000 entities; record scanned entity count and additional heap usage.
8. Design a ProductSearchPort for an adapter with native queries while keeping the service-facing API unchanged.

Hint: Before writing more code, write down the semantics of each filter, the order of application, the list of supported sorts, and the meaning of totalElements. A clear contract keeps the implementation, API, and tests aligned.

## References

- [Spring Data KeyValue – Reference Documentation](https://docs.spring.io/spring-data/keyvalue/reference/)
- [Spring Data KeyValue – KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data Commons – Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html)
- [Spring Data Commons – Page API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html)
- [Spring Data Commons – Pageable API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Pageable.html)
