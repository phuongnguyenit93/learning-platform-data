# Building Sort by One or Multiple Properties

Spring Data KeyValue allows describing result ordering using `Sort`. A `Sort` can sort by a single property or combine multiple `Order` instances in priority order. With the Map adapter and the default query engine, property values are read from domain objects for in-memory comparison. When using `KeyValueTemplate`, attach `Sort` to `KeyValueQuery`; when using a repository that supports paging and sorting, pass `Sort` directly to the corresponding read method.

Sorting by multiple properties is generally evaluated from left to right: the first property determines the primary order; subsequent properties only break ties when earlier values are equal. Therefore, choose the property order according to business requirements and add a stable tie-breaker property, such as ID, if consistent results are needed when multiple records share the same sort values.

## 1. Preparing the Data Model

Suppose the application manages a product catalog. Each product has an ID, name, category, price, and creation timestamp. These properties are sufficient to demonstrate ascending, descending, and multi-criteria sorting.

```java
package com.example.keyvalue.product;

import java.math.BigDecimal;
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private BigDecimal price;
    private Instant createdAt;

    protected Product() {
    }

    public Product(String id, String name, String category,
                   BigDecimal price, Instant createdAt) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.price = price;
        this.createdAt = createdAt;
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

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

`@KeySpace("products")` defines the storage scope, while `@Id` marks the ID. The properties used for sorting are JavaBean properties: `name`, `category`, `price`, and `createdAt`. Data types should have clear comparison rules; for example, `String`, `BigDecimal`, and `Instant` all have a natural order.

The repository can be declared as follows:

```java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

## 2. Sorting by a Single Property

The `Sort` class belongs to Spring Data Commons. You can create an ascending order with `Sort.by(...)`:

```java
import org.springframework.data.domain.Sort;

Sort sortByName = Sort.by("name");
```

If no direction is specified, `Sort.by("name")` uses the ascending direction (`ASC`). You can write it explicitly so the intent is clear to readers:

```java
Sort ascendingByName =
        Sort.by(Sort.Direction.ASC, "name");

Sort descendingByPrice =
        Sort.by(Sort.Direction.DESC, "price");
```

Another way is to create an `Order` and convert it into a `Sort`:

```java
Sort sort = Sort.by(Sort.Order.asc("name"));

Sort reverse = Sort.by(Sort.Order.desc("price"));
```

`ASC` places smaller values before larger values according to the data type's comparison order. `DESC` reverses that order. For strings, the result depends on the string comparison rules used by the comparator; you should not assume alphabetical order is identical across all locales or adapters.

## 3. Combining Multiple Properties

When multiple criteria are needed, create a `Sort` from multiple `Order` instances:

```java
Sort sort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price"),
        Sort.Order.asc("name")
);
```

Ordering is applied using left-to-right priority:

1. Sort `category` ascending.
2. If two products have the same `category`, sort `price` descending.
3. If both `category` and `price` are equal, sort `name` ascending.

Example data:

| ID | Category | Price | Name |
|---|---|---:|---|
| P-01 | Accessory | 250.000 | Cable |
| P-02 | Accessory | 450.000 | Mouse |
| P-03 | Accessory | 450.000 | Adapter |
| P-04 | Display | 3.900.000 | Monitor |
| P-05 | Display | 3.200.000 | Stand |

With `category ASC, price DESC, name ASC`, the result will have the following order:

| Order | ID | Reason |
|---:|---|---|
| 1 | P-03 | Accessory comes before Display; price 450.000; Adapter comes before Mouse |
| 2 | P-02 | Same category and price as P-03, name Mouse comes after Adapter |
| 3 | P-01 | Same category but lower price |
| 4 | P-04 | Display; price 3.900.000 comes before 3.200.000 |
| 5 | P-05 | Same category but lower price |

You can specify multiple properties with the same direction:

```java
Sort sort = Sort.by("category", "name");
```

In this form, both properties default to ascending. When sort directions differ, or when you want to clearly express priority order, use `Sort.Order` for each property.

## 4. Using Sort with KeyValueTemplate

`KeyValueTemplate` accepts a `KeyValueQuery`, in which you can specify filter criteria and sort order. For example, retrieve only products in the Accessory category, then sort by price and name:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class ProductCatalog {

    private final KeyValueOperations template;

    public ProductCatalog(KeyValueOperations template) {
        this.template = template;
    }

    public Iterable<Product> findAccessories() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("category == 'Accessory'");

        query.setSort(Sort.by(
                Sort.Order.desc("price"),
                Sort.Order.asc("name")
        ));

        return template.find(query, Product.class);
    }
}
```

The query criteria and sort path are two independent parts: the filter expression determines which records are kept; `Sort` determines the order of the matching records.

If you only need to sort all products without filter criteria, `KeyValueOperations` provides `findAll(Sort, Class<T>)`:

```java
Sort sort = Sort.by(Sort.Order.desc("price"), Sort.Order.asc("id"));
Iterable<Product> result = template.findAll(sort, Product.class);
```

There is no need to create a dummy condition just to hold a Sort.

## 5. Using Sort via Repository

Spring Data repositories that support sorting can accept a `Sort` object directly:

```java
Iterable<Product> productsByPrice =
        productRepository.findAll(
                Sort.by(Sort.Direction.ASC, "price")
        );
```

Sorting by multiple criteria uses the same approach:

```java
Sort sort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
);

Iterable<Product> result = productRepository.findAll(sort);
```

`KeyValueRepository` in Spring Data KeyValue configuration provides repository operations corresponding to paging and sorting. If the application defines a custom repository interface extending only `CrudRepository`, or uses a custom base repository, confirm whether that interface declares methods accepting `Sort`.

There is no need to create a separate repository method for each fixed order if the `findAll(Sort)` API already meets the requirement. When there is a specific business rule, you can create a method or service wrapper to encapsulate a predefined `Sort`.

## 6. Sorting by Nested Properties

A sort property can be a nested path if the query engine and property accessor in use support it. Suppose `Product` has a `manufacturer` object with a `name` property:

```text
Product
├── id
├── name
└── manufacturer: Manufacturer
    └── name
```

You can describe the path using dot notation:

```java
Sort sort = Sort.by(
        Sort.Order.asc("manufacturer.name"),
        Sort.Order.asc("name")
);
```

`manufacturer.name` is the primary criterion; the product's `name` is the secondary criterion. The path must match the actual JavaBean properties. The root object needs `getManufacturer()` and the `Manufacturer` type needs `getName()`.

If the intermediate `manufacturer` object can be `null`, the comparator may fail to read the path when sorting. Decide how the model handles missing data, test with null objects, and verify the comparator's null-handling capability. An invalid path like `manufacturer.companyName` does not automatically become valid just because some products have `manufacturer == null`.

## 7. Adding a Secondary Criterion for Stable Ordering

If you only sort by `category`, multiple products in the same category will have equal sort values. The relative order of those products may depend on insertion order or how the adapter iterates over the data.

With the Map adapter, you should not rely on Map iteration order as the business result order. If users need a stable order across queries, add a unique secondary criterion, usually the ID:

```java
Sort stableSort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.asc("name"),
        Sort.Order.asc("id")
);
```

The ID becomes the final tie-breaker. If `category` and `name` are equal, the ID determines the order. This is especially useful for pagination: having a deterministic order reduces the chance of a record changing position between page fetches when data is unchanged.

A tie-breaker does not replace data synchronization mechanisms. If a product is updated or added between two pagination requests, page results can still change. For consistent snapshot requirements, a transaction or snapshot mechanism supported by the actual adapter is required.

## 8. Case-Insensitive Sorting

For string properties, `Sort.Order` provides the `ignoreCase()` method:

```java
Sort sort = Sort.by(
        Sort.Order.asc("name").ignoreCase(),
        Sort.Order.asc("id")
);
```

`ignoreCase()` requests case-insensitive string comparison. Only use it with string properties. If the adapter or comparator does not support this option, verify actual behavior; do not assume every storage system applies the same collation rules.

Case-insensitive comparison also does not mean Vietnamese diacritic normalization or locale-specific comparison. If business logic requires a specific language order, you must choose an appropriate comparator/collation and test with representative Vietnamese data.

## 9. Handling Null Values in Order

A property used for sorting may hold a `null` value. `Sort.Order` provides options such as `nullsFirst()` and `nullsLast()` to express the desired behavior:

```java
Sort sort = Sort.by(
        Sort.Order.asc("price").nullsLast(),
        Sort.Order.asc("id")
);
```

In the example, products with a null `price` are requested to appear after products with non-null values. However, `NullHandling` is a hint to the execution layer; whether the hint is respected depends on the query engine and adapter. Test the comparator in use before treating this as a strict contract.

If null is an invalid state for business data, a better approach may be validation to prevent storing null values. If null is valid, clearly define whether it comes first or last and test multi-property sorting cases as well.

## 10. Building Sort from User Selection

APIs often receive sort field names and sort directions from query parameters. You should not pass an arbitrary string from the request directly into `Sort.by(...)`, because an invalid property can cause the query to fail and expose too many details of the domain model.

Instead, map allowed API values to fixed property paths:

```java
String property = switch (requestedSort) {
    case "name" -> "name";
    case "price" -> "price";
    case "created" -> "createdAt";
    default -> throw new IllegalArgumentException("Unsupported sort field");
};

Sort.Direction direction = switch (requestedDirection.toLowerCase()) {
    case "asc" -> Sort.Direction.ASC;
    case "desc" -> Sort.Direction.DESC;
    default -> throw new IllegalArgumentException("Unsupported sort direction");
};

Sort sort = Sort.by(direction, property).and(Sort.by("id"));
```

In this example, `id` is an ascending tie-breaker. The application only allows three defined sort fields; requests cannot pick internal fields or arbitrary paths.

If multiple sort fields are allowed, clearly define priority order, maximum count, and valid directions for each field. Never accept a complete SpEL expression string from users.

## 11. Combining Sort with Pagination

Sort is often combined with `Pageable` to retrieve a portion of results in the selected order. For example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Sort sort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);
Page<Product> firstPage = productRepository.findAll(pageable);
```

`PageRequest.of(0, 20, sort)` requests the first page, up to 20 elements, and the order described by `sort`. Page numbers are zero-based. The specific paging API depends on the repository interface used by the application; for repositories that do not support `Pageable`, sorting and limiting can be applied using the adapter's corresponding query/template API.

With the Map adapter, sorting and pagination typically happen in memory over the keyspace's dataset. Fetching only 20 results does not mean the adapter only needs to read or sort 20 entries. Depending on the query engine, it may need to scan and sort the entire matching set before slicing the page.

## 12. Sorting Cost in the Map Adapter

The Map adapter stores data in memory and does not automatically build indexes for every property. Direct lookup by ID can use the Map key, whereas sorting by `name`, `price`, or nested paths typically requires reading values across many objects.

For `n` objects to sort, a standard comparison-based sorting algorithm costs around `O(n log n)` comparisons and requires auxiliary memory depending on the implementation. If each comparison must traverse multiple object levels, property access cost also increases with path depth.

Some practical guidelines:

- Only sort the necessary dataset using appropriate filter criteria.
- Keep the number of criteria sufficient and choose data types with efficient comparisons.
- Add an explicit tie-breaker instead of relying on Map order.
- Avoid getters with side effects or expensive computations.
- Measure performance with record counts close to the production environment.
- Choose an adapter with indexing or storage-side sorting when datasets are large.

The Map adapter is suitable for practice, temporary data, and small in-memory datasets. It should not be treated as a database capable of arbitrarily optimizing every sort query.

## 13. Testing Result Ordering

Tests should verify the final order, not just verify that the query runs without throwing an exception. Use data with duplicate values in the primary criterion to prove that secondary criteria are applied.

Example with a repository:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Sort;

@SpringBootTest
class ProductSortingTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void setUp() {
        products.deleteAll();
        products.save(new Product("P-01", "Cable", "Accessory",
                new BigDecimal("250000"), Instant.parse("2026-01-01T00:00:00Z")));
        products.save(new Product("P-02", "Mouse", "Accessory",
                new BigDecimal("450000"), Instant.parse("2026-01-02T00:00:00Z")));
        products.save(new Product("P-03", "Adapter", "Accessory",
                new BigDecimal("450000"), Instant.parse("2026-01-03T00:00:00Z")));
        products.save(new Product("P-04", "Monitor", "Display",
                new BigDecimal("3900000"), Instant.parse("2026-01-04T00:00:00Z")));
    }

    @Test
    void sortsByCategoryThenPriceDescendingThenNameAscending() {
        Sort sort = Sort.by(
                Sort.Order.asc("category"),
                Sort.Order.desc("price"),
                Sort.Order.asc("name")
        );

        List<String> ids = toIds(products.findAll(sort));

        assertThat(ids).containsExactly("P-03", "P-02", "P-01", "P-04");
    }

    private List<String> toIds(Iterable<Product> result) {
        java.util.ArrayList<String> ids = new java.util.ArrayList<>();
        result.forEach(product -> ids.add(product.getId()));
        return ids;
    }
}
```

The `toIds` helper converts the `Iterable<Product>` result into a list of IDs so the assertion verifies the exact order. In real projects, call `findAll(sort)` only once per test run to avoid repeating read and sort operations.

Additional cases worth testing:

| Case | What to verify |
|---|---|
| Single property ASC | Values increase in the expected order |
| Single property DESC | Order is reversed |
| Multiple properties | Subsequent criteria only break ties when prior criteria are equal |
| ID tie-breaker | Stable order when business values are equal |
| Nested property | Valid paths are read correctly |
| Null property | Behavior matches the comparator's null handling |
| `ignoreCase()` | Strings are compared according to query engine requirements |
| Non-existent property path | Errors are detected and handled clearly |
| Sort combined with Pageable | Page contains the exact elements in the selected order |

## 14. Common Mistakes

### Misunderstanding Priority Order of Multiple Orders

`Sort.by(category, price, name)` does not mean the three criteria have equal weight. The first property is the primary criterion; subsequent properties only break ties when prior values are equal. Set the order according to business priority.

### Forgetting Sort Direction

`Sort.by("price")` defaults to ascending. If you want higher prices first, use `Sort.Order.desc("price")` or `Sort.by("price").descending()`.

### Using Non-JavaBean Property Names

`Sort` requires a property name that the object accessor can read, such as `createdAt`, not SQL column names, JSON field names, or UI labels if they differ from the Java model.

### Omitting a Tie-Breaker

Records with the same sort values may appear in insertion order or the adapter's iteration order. Add an ID or a unique property at the end of the `Order` list when stable results are required.

### Assuming Identical Null Handling Across All Adapters

`nullsFirst()` and `nullsLast()` express intent, but the query engine or adapter may not support them identically. Test with actual null data.

### Accepting Arbitrary Sort Paths from Requests

Invalid properties cause queries to fail and may expose internal structure. Use an allowlist mapping API field names to property paths permitted by the application.

### Thinking Pagination Eliminates All Sorting Cost

The Map adapter may have to scan and sort the entire matching set before taking a page. For large datasets, consider an adapter with indexing and storage-side sorting.

## 15. Sort Building Checklist

- [ ] Selected the right root entity and keyspace.
- [ ] Every property path exists and can be accessed by the comparator.
- [ ] Property data types have clear comparison rules.
- [ ] Determined ASC or DESC direction for each criterion.
- [ ] Order of `Order` instances reflects exact business priority.
- [ ] Added a unique tie-breaker if stable ordering is required.
- [ ] Decided how to handle null values and case sensitivity.
- [ ] User-selected property paths are restricted by an allowlist.
- [ ] Tested result order, nested paths, and null cases.
- [ ] Evaluated sorting cost when combined with pagination on the Map adapter.

## 16. Self-Check Exercises

1. Which sort direction does `Sort.by("name")` use if none is specified?
2. With `category ASC`, `price DESC`, `name ASC`, which criterion determines the order first?
3. Why should you add ID as a tie-breaker when sorting and paginating?
4. Does `ignoreCase()` compare strings according to Vietnamese rules or a desired locale?
5. Is `nullsLast()` guaranteed to behave identically across all query engines and adapters?
6. Why should you not pass a sort property directly from a request into `Sort.by()`?
7. Why does fetching a 20-element page from the Map adapter not necessarily sort only 20 objects?

**Hint:** Create a dataset with multiple products sharing the same `category` and `price`, then predict the order after each criterion. Next, add ID as the final criterion and check whether the result is stable.

## References

- [Spring Data Commons – Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.sorting)
- [Spring Data KeyValue – Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue – KeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/KeyValueRepository.html)
