# Static Sorting with OrderBy and Dynamic Sorting with Sort

Spring Data Repositories support two ways to specify result ordering: **static sorting** written directly in the method name using `OrderBy`, and **dynamic sorting** passed at call time using `Sort`. Static sorting fits when the ordering is a fixed part of business logic; `Sort` fits when the same query must serve multiple sort orders requested by the caller.

In `SPRING_DATA_KEY_VALUE`, the Repository parses the query method and delegates the query request down to the KeyValue infrastructure. The parser understanding `OrderBy` or accepting a `Sort` parameter does not mean every adapter shares the same sorting capabilities, null handling, or performance. The final outcome depends on the query engine, `KeyValueAdapter`, and configured backend.

## 1. Static Sorting with `OrderBy`

`OrderBy` is placed at the end of a Repository method name to declare sort properties and ascending or descending direction. Spring Data parses the property names and sort directions when creating the query.

Example:

```java
List<Product> findByActiveTrueOrderByPriceAsc();

List<Product> findByCategory_NameOrderByCreatedAtDesc(String categoryName);

List<Product> findTop10ByActiveTrueOrderByPriceAscNameAsc();
```

Meaning:

- `OrderByPriceAsc`: sort by `price` ascending.
- `OrderByCreatedAtDesc`: sort by `createdAt` descending.
- `OrderByPriceAscNameAsc`: sort by `price` ascending; if prices are equal, sort by `name` ascending.
- `Top10`: limits to at most ten results; combined with `OrderBy` to determine which ten elements are selected.

`Asc` means ascending and `Desc` means descending. If no direction is specified, the parser's default rule is ascending; write `Asc` or `Desc` explicitly to keep method names readable.

### Multi-Property Ordering

Multiple property-and-direction pairs can be chained in a single `OrderBy` clause:

```java
List<Product> findByActiveTrueOrderByPriceDescCreatedAtAscNameAsc();
```

Priority order goes from left to right:

1. `price` descending.
2. If two products have the same price, compare `createdAt` ascending.
3. If both fields above are equal, compare `name` ascending.

Multi-property ordering is useful when deterministic results are needed. Sorting solely by `price` may cause products with equal prices to appear in different orders across queries or backends. You can append ID as the final criterion to produce a deterministic order:

```java
List<Product> findByActiveTrueOrderByPriceAscIdAsc();
```

## 2. Dynamic Sorting with `Sort`

When ordering needs to change per request, you can add a `Sort` parameter to the query method. The caller passes the sort properties and directions when invoking the method.

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByActiveTrue(Sort sort);

    List<Product> findByCategory_Name(String categoryName, Sort sort);
}
```

The service can choose the ordering as needed:

```java
Sort sort = Sort.by(
        Sort.Order.asc("price"),
        Sort.Order.desc("createdAt")
);

List<Product> products = productRepository.findByActiveTrue(sort);
```

In this example, products are sorted by `price` ascending; if prices are equal, by `createdAt` descending. The same query method can be invoked with a different `Sort` without declaring additional Repository methods.

### Creating `Sort` Concisely

Spring Data provides several ways to construct a `Sort` object:

```java
Sort byPrice = Sort.by("price");

Sort newestFirst = Sort.by(Sort.Direction.DESC, "createdAt");

Sort byPriceThenName = Sort.by("price").ascending()
        .and(Sort.by("name").ascending());

Sort noSorting = Sort.unsorted();
```

`Sort.unsorted()` indicates that the caller requests no additional ordering. Check whether the query method already has static ordering before using this value; if the method has `OrderBy`, static ordering remains part of the query.

## 3. Comparing `OrderBy` and `Sort`

| Criterion | `OrderBy` | `Sort` |
|---|---|---|
| Declaration | In the Repository method name | Parameter passed when invoking the method |
| Flexibility | Fixed order per method | Caller can change ordering per invocation |
| Readability | Clear for a few fields and stable rules | Concise when many sort choices exist |
| Reusability | May require multiple methods for different orders | One method can accept many `Sort` configurations |
| Best suited for | Business rules that are always the same | Search screens, admin lists, or APIs letting users choose sort order |

For example, if a product list must always be displayed in ascending price order, `findByActiveTrueOrderByPriceAsc()` expresses that intent directly. If a screen lets users choose price, name, or creation date, `findByActiveTrue(Sort sort)` is more flexible.

Do not create multiple methods that differ only in ordering if callers need to change sort order frequently. Conversely, if ordering is a mandatory business rule, declaring it statically in the method name prevents callers from accidentally passing a different order.

## 4. Property Paths in `Sort`

Properties used in `Sort` must correspond to entity properties according to the mapping used by Spring Data. For nested properties, paths can be expressed with dot notation:

```java
Sort sort = Sort.by(
        Sort.Order.asc("category.name"),
        Sort.Order.desc("price")
);
```

Here, `category.name` means traversing from `Product`'s `category` property to the `Category` object's `name` property. The path must exist in the entity graph, and the adapter/query engine must support sorting by nested properties.

If a property name is misspelled or the path is invalid, the query may fail at creation or execution time. If the adapter only supports sorting on simple fields, use supported properties or adjust the data structure for querying.

## 5. Multi-Field Sorting and Precedence

When passing multiple `Sort.Order` entries, declaration order determines precedence:

```java
Sort sort = Sort.by(
        Sort.Order.desc("statusPriority"),
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);
```

This is interpreted in order:

1. Groups with higher `statusPriority` come first.
2. Within the same priority, older records by `createdAt` come first.
3. If both values are equal, `id` breaks the tie.

The final property should usually be a unique key, such as ID, to ensure deterministic ordering among records with equal values in preceding fields. This is especially useful when combining sorting with pagination or reading data across multiple requests.

## 6. Customizing `Sort.Order`

`Sort.Order` lets you describe sorting details more precisely. Example:

```java
Sort sort = Sort.by(
        Sort.Order.asc("name").ignoreCase(),
        Sort.Order.desc("createdAt")
);
```

`ignoreCase()` requests case-insensitive comparison for string properties supported by the query engine. Do not apply this option to arbitrary data types; it is only meaningful for string comparisons.

Spring Data also lets you specify null-handling hints:

```java
Sort sort = Sort.by(
        Sort.Order.asc("displayName").nullsLast(),
        Sort.Order.desc("createdAt")
);
```

`nullsFirst()` and `nullsLast()` express the desired placement of null values. These are hints to the execution layer; do not assume every adapter/backend obeys them identically. If null ordering affects business logic, test against the actual adapter and backend.

## 7. Request-Driven Dynamic Sorting Must Be Controlled

In web applications, users may choose sort columns and directions. Never convert an arbitrary property string from a query parameter straight into `Sort` without validation. Non-existent properties can cause errors, and allowing sorting on sensitive fields can expose data structure or trigger expensive queries.

Example using an allowlist of properties:

```java
import java.util.Set;

import org.springframework.data.domain.Sort;

public class ProductSortFactory {

    private static final Set<String> ALLOWED_PROPERTIES = Set.of(
            "name",
            "price",
            "createdAt"
    );

    public Sort create(String property, Sort.Direction direction) {
        if (!ALLOWED_PROPERTIES.contains(property)) {
            throw new IllegalArgumentException("Unsupported sort property");
        }

        return Sort.by(new Sort.Order(direction, property))
                .and(Sort.by(Sort.Order.asc("id")));
    }
}
```

This factory allows sorting only by three public properties and always appends `id` as a tie-breaker. In a real application, validate `direction` parsed from the request against valid `ASC`/`DESC` values; never concatenate request strings into backend query statements.

The allowlist should also reflect adapter capabilities. A property existing on an entity is not necessarily supported for sorting or efficient execution by the backend.

## 8. Combining Sorting with Result Limits and Pagination

Sort only defines ordering; it does not limit the number of results on its own. You can combine sorting with `Top` or `First` modifiers in a query method:

```java
List<Product> findTop20ByActiveTrue(Sort sort);
```

If the query method and adapter support a `Sort` parameter alongside a limit, the caller can request up to twenty products in the passed order. Verify that the method signature is supported by the repository infrastructure of the version in use.

Pagination is a separate requirement. `Pageable` can carry page number, page size, and sort information in repositories that support paging:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<Product> findByActiveTrue(Pageable pageable);
```

Do not infer from an adapter supporting `Sort` that it also supports efficient pagination. An implementation might fetch many values and sort or slice them in memory. With `MapKeyValueAdapter`, evaluate keyspace size and scan/sort cost before using it for large datasets.

## 9. Performance and Differences Across Adapters

Sorting can be resource-intensive if the backend must load many values, compare elements, and build an ordering. Optimization capabilities depend on the adapter/backend:

- The backend may support indexes suitable for the sort field.
- The adapter may push sorting down to the backend or handle it on the application side.
- Multi-field sorting may require composite indexes or multi-step processing.
- Nested properties, ignore-case, and null handling might not be supported by every query engine.
- For large datasets, in-memory sorting and paging can increase latency and memory usage.

`MapKeyValueAdapter` is an in-memory adapter serving the KeyValue model. Do not assume Map automatically maintains indexes for every entity property. Measure with near-realistic data volumes and inspect the adapter implementation before relying on any performance characteristic.

## 10. Testing Result Ordering

A sorting test should include data with equal values, null values where allowed, and multiple data types to compare. For example, to test `price ASC, id ASC`, create:

| ID | Price | Expected Result |
|---|---:|---:|
| P-03 | 100 | Position 1 |
| P-01 | 100 | Position 2 |
| P-02 | 150 | Position 3 |

With the data above, the final order must be `P-01`, `P-03`, `P-02` if the sort criteria are price ascending then ID ascending. This order clearly defines how two products with the same price are handled.

Items to verify:

1. `OrderBy` returns results in the expected ascending/descending direction.
2. Dynamic `Sort` can vary the order across calls to the same query method.
3. Multiple properties are applied in the exact priority order.
4. Sorting by nested properties works if the adapter claims support.
5. `ignoreCase` and null handling produce results matching the backend.
6. `Top` or paging selects the expected result subset after sorting.
7. Sorting with ID as the final criterion produces deterministic order when primary fields are equal.

Unit tests can verify how a service constructs `Sort`; integration tests against the adapter/backend must verify actual ordering. Do not use results from one adapter to infer that every adapter shares the same collation rules, null handling, or performance.

## 11. Key Takeaways

- `OrderBy` declares a fixed order directly in the query method name; `Sort` passes dynamic ordering when calling the Repository.
- `Asc` is ascending and `Desc` is descending; multiple properties take precedence in declaration order.
- A unique ID can be appended as the final criterion for deterministic results when primary sort fields are equal.
- `Sort.Order` supports options such as `ignoreCase`, `nullsFirst`, and `nullsLast`, though the adapter/backend determines actual support.
- Properties in `Sort` must match property paths recognized by the mapping/query engine; nested properties require adapter support.
- Sorting is not the same as result limiting or pagination; `Top`, `First`, and `Pageable` are separate mechanisms whose support must be verified.
- When accepting sort parameters from requests, allow only vetted properties and test against the actual adapter/backend.
