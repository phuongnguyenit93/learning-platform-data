# Combining Multiple Dynamic Conditions with KeyValueOperations

A repository often starts with a few fixed query methods such as `findByCategory` or `findByActiveTrue`. When a search screen has multiple optional filters, the number of condition combinations grows rapidly: users may filter by category, price range, status, keyword, or combine multiple condition groups. Declaring a separate repository method for every combination bloats the interface and makes it hard to maintain.

Spring Data KeyValue lets you extend a repository with a custom fragment. The fragment can accept domain filters, construct a `java.util.function.Predicate` according to the conditions actually provided, wrap the predicate in a `KeyValueQuery`, and invoke `KeyValueOperations`. This keeps the search API at the domain level while leveraging the adapter's Predicate-capable query engine.

## When Should You Use Dynamic Queries?

Suppose a product search page has the following filters:

- Product category.
- Keyword in the name.
- Minimum and maximum price.
- Active status.

Users might enter only a keyword, select only a category, or combine all four conditions. With `n` independent filters, the number of on/off combinations can reach `2^n`. You do not need to create a separate repository method for each combination; you can represent the active conditions with a single Predicate.

Dynamic queries fit when conditions come from a request or configuration and only a subset of conditions is provided. If a query is very simple, fixed, and frequently used, a derived query remains easy to read. If you need joins, aggregations, indexes, or complex backend queries, check the adapter's capabilities before choosing an in-memory Predicate.

## Architecture of a Repository Fragment

A repository fragment is an extension with its own interface and implementation. The main repository combines that fragment with `KeyValueRepository`:

~~~mermaid
flowchart TD
    A["ProductRepository"] --> B["KeyValueRepository<Product, String>"]
    A --> C["ProductSearch"]
    C --> D["ProductSearchImpl"]
    D --> E["KeyValueOperations"]
    E --> F["KeyValueTemplate"]
    F --> G["KeyValueAdapter"]
    G --> H["QueryEngine"]
~~~

Each component has a specific responsibility:

| Component | Responsibility |
|---|---|
| `ProductRepository` | Unified repository API for the Product domain |
| `KeyValueRepository` | Standard CRUD operations |
| `ProductSearch` | Extended filter-based search contract |
| `ProductSearchImpl` | Builds criteria and invokes operations |
| `KeyValueOperations` | KeyValue-level query API |
| `KeyValueTemplate` | Dispatches queries down to the adapter |
| `PredicateQueryEngine` | Evaluates Java Predicates against values provided by the adapter |

The fragment implementation should contain only domain-specific query logic. Common CRUD operations remain handled by the base repository.

## Declaring the Entity and Filter

Example product entity:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String category;
    private String name;
    private BigDecimal price;
    private boolean active;

    public String getId() {
        return id;
    }

    public String getCategory() {
        return category;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isActive() {
        return active;
    }

    // Constructor, setters, and other accessors omitted.
}
~~~

Create an object holding the optional criteria. The example below uses a Java record for brevity; if the project uses an older Java version, you can replace it with a POJO having a constructor and getters:

~~~java
import java.math.BigDecimal;

public record ProductFilter(
        String category,
        String nameContains,
        BigDecimal minPrice,
        BigDecimal maxPrice,
        Boolean active
) {
}
~~~

Fields can be null when the user does not supply a filter. Distinguish null from a valid value such as `false`: for the `active` property, `Boolean` lets you represent all three states: "no filter", "active only", and "inactive only".

## Declaring the Fragment and Main Repository

The fragment interface declares only the search behavior:

~~~java
import java.util.List;

public interface ProductSearch {

    List<Product> search(ProductFilter filter);

    long countMatching(ProductFilter filter);

    boolean existsMatching(ProductFilter filter);
}
~~~

The main repository extends both the CRUD repository and the fragment:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String>, ProductSearch {
}
~~~

Spring Data composes the fragment implementation into the repository proxy when it discovers the implementation via naming conventions and package scanning. For a fragment named `ProductSearch`, the conventional implementation is `ProductSearchImpl`. Place the implementation in a package scanned by the component/repository infrastructure or register the bean according to your project configuration.

## Configuring a Predicate-Capable Query Engine

The condition in the example is `java.util.function.Predicate<Product>`. The adapter must use a query engine that understands this criteria type. With the Map adapter, you can configure `PredicateQueryEngine`:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new PredicateQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

If the template is created manually, make sure the repository and fragment share the same adapter, mapping context, and data store. `SpELQueryEngine` evaluates SpEL criteria; it does not automatically understand a Java Predicate wrapped in `KeyValueQuery`. Choose a query engine compatible with the criteria type your fragment produces.

## Building a Predicate from Optional Filters

The idea is to start with an always-true condition, then append each condition when a filter has a value:

~~~java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.function.Predicate;

public final class ProductPredicates {

    private ProductPredicates() {
    }

    public static Predicate<Product> from(ProductFilter filter) {
        Predicate<Product> predicate = product -> true;

        if (filter == null) {
            return predicate;
        }

        if (hasText(filter.category())) {
            String category = filter.category().trim();
            predicate = predicate.and(
                    product -> category.equals(product.getCategory())
            );
        }

        if (hasText(filter.nameContains())) {
            String term = filter.nameContains()
                    .trim()
                    .toLowerCase(Locale.ROOT);

            predicate = predicate.and(product ->
                    product.getName() != null
                    && product.getName().toLowerCase(Locale.ROOT).contains(term)
            );
        }

        if (filter.minPrice() != null) {
            BigDecimal minimum = filter.minPrice();
            predicate = predicate.and(product ->
                    product.getPrice() != null
                    && product.getPrice().compareTo(minimum) >= 0
            );
        }

        if (filter.maxPrice() != null) {
            BigDecimal maximum = filter.maxPrice();
            predicate = predicate.and(product ->
                    product.getPrice() != null
                    && product.getPrice().compareTo(maximum) <= 0
            );
        }

        if (filter.active() != null) {
            boolean active = filter.active();
            predicate = predicate.and(product ->
                    product.isActive() == active
            );
        }

        return predicate;
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }
}
~~~

Each condition is added with `and`, so all provided filters must hold simultaneously. Normalizing strings before building the lambda avoids repeating `trim` and `toLowerCase` for each entity. Use `Locale.ROOT` so lowercasing does not depend on the host machine's locale.

The predicate also handles null in attributes that may be missing. For example, a product without a price will not match a minimum or maximum price filter. If business rules treat a null price as 0 or place such items in a separate group, write that rule explicitly.

## Combining AND and OR Conditions

Independent filters are usually combined with AND. However, you may need an OR group—such as products in category `books` or whose name contains `guide`, while still being active:

~~~java
Predicate<Product> inBooks =
        product -> "books".equals(product.getCategory());

Predicate<Product> nameIsGuide =
        product -> product.getName() != null
                && product.getName().toLowerCase(Locale.ROOT).contains("guide");

Predicate<Product> active =
        Product::isActive;

Predicate<Product> criteria =
        inBooks.or(nameIsGuide).and(active);
~~~

In Java, Predicate's `and` and `or` short-circuit. The expression above is equivalent to `(inBooks OR nameIsGuide) AND active`. When condition groupings get more complex, assign groups to separate variables or create helper methods so precedence is never misunderstood.

A dynamic filter can also contain a list of selected values. For example:

~~~java
import java.util.Set;

Set<String> categories = Set.of("books", "games");

Predicate<Product> inSelectedCategories =
        product -> categories.contains(product.getCategory());
~~~

If the collection is empty, you must decide the business meaning. It can mean either no filter applied or no matching results; do not leave the meaning dependent on accidental implementation details.

## Wrapping the Predicate in KeyValueQuery

The fragment turns the Predicate into a `KeyValueQuery` and calls operations:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class ProductSearchImpl implements ProductSearch {

    private final KeyValueOperations operations;

    public ProductSearchImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    private KeyValueQuery<Predicate<Product>> query(ProductFilter filter) {
        return new KeyValueQuery<>(ProductPredicates.from(filter));
    }

    @Override
    public List<Product> search(ProductFilter filter) {
        KeyValueQuery<Predicate<Product>> query = query(filter);
        query.setSort(Sort.by(
                Sort.Order.asc("name"),
                Sort.Order.asc("id")
        ));

        Iterable<Product> result = operations.find(query, Product.class);
        List<Product> products = new ArrayList<>();
        result.forEach(products::add);
        return products;
    }

    @Override
    public long countMatching(ProductFilter filter) {
        return operations.count(query(filter), Product.class);
    }

    @Override
    public boolean existsMatching(ProductFilter filter) {
        return operations.exists(query(filter), Product.class);
    }
}
~~~

The `search` method sorts by name and then uses ID as a secondary criterion for deterministic ordering when names collide. Specific sorting behavior depends on the configured sort accessor and query engine. If the adapter does not support sorting on this property, choose an appropriate accessor or sort in the application layer for datasets of acceptable size.

`countMatching` and `existsMatching` reuse the same criteria builder. If you only need to know whether results exist, `exists` avoids fetching all entities into the application. If you need a total count, `count` avoids loading and counting the full list manually.

## Adding Pagination to Dynamic Queries

When you need to limit the number of results, you can set offset and limit on `KeyValueQuery`:

~~~java
public List<Product> searchPage(
        ProductFilter filter,
        int page,
        int size
) {
    if (page < 0 || size <= 0) {
        throw new IllegalArgumentException("Invalid page or size");
    }

    long offset = (long) page * size;

    KeyValueQuery<Predicate<Product>> query = query(filter)
            .skip(offset)
            .limit(size);

    query.setSort(Sort.by(
            Sort.Order.asc("name"),
            Sort.Order.asc("id")
    ));

    List<Product> result = new ArrayList<>();
    operations.find(query, Product.class).forEach(result::add);
    return result;
}
~~~

Offset and limit are meaningful only when the query engine and adapter support them. Verify the API of your version and test actual results. If data changes between page fetches, offset pagination can skip or duplicate records; sorting with a tie-breaker yields deterministic ordering but does not create an immutable snapshot.

If the API needs to return both the total count and the page list, run a separate count query. Two separate calls may observe two different data states under concurrent updates, unless the backend provides an appropriate snapshot or transaction.

## Validating and Sanitizing Filters

Because a Predicate is Java code running in the application, validating input before building the predicate is important:

- Reject price ranges where `minPrice` is greater than `maxPrice`.
- Cap keyword length to avoid expensive string comparisons.
- Normalize categories and identifiers according to domain rules.
- Define clearly what null, empty strings, and empty collections mean.
- Do not let clients pass arbitrary property names and turn them directly into sort paths.
- Enforce access control before performing the search; Predicates do not replace authorization.

Example of validating a price range:

~~~java
if (filter.minPrice() != null
        && filter.maxPrice() != null
        && filter.minPrice().compareTo(filter.maxPrice()) > 0) {
    throw new IllegalArgumentException("minPrice must not exceed maxPrice");
}
~~~

Do not introduce side effects inside a Predicate, such as updating entities, writing files, or calling external services. The query engine may evaluate the predicate across many elements, and evaluation order is not a business contract.

## Limitations to Understand Before Extending

Dynamic Predicates are flexible, but they do not turn the Map adapter into an indexed database management system:

| Concern | What to keep in mind |
|---|---|
| Filtering cost | An in-memory adapter may have to evaluate many values in the keyspace |
| Indexes | There are no default indexes on arbitrary properties or nested paths |
| Sorting | Depends on the sort accessor and query engine |
| Pagination | Requires deterministic sorting; offsets can shift when data changes |
| Consistency | `find`, `count`, and `exists` are separate calls, not on a shared snapshot by default |
| Concurrency | Predicates do not lock data and do not prevent lost updates |
| Durability | The Map adapter keeps data in process memory, not persisted across restarts by default |

For large datasets or complex queries, consider a backend that supports server-side filtering, indexing, sorting, and pagination. The fragment can still preserve the domain API while its implementation is swapped to a query mechanism suited to that backend.

## Testing Repository Fragments

Test both the predicate-building logic and integration with the query engine:

1. No filters: verify the default rule, such as returning all products within the allowed scope.
2. Category filter only: only products matching the category are returned.
3. Name filter only: handles case sensitivity and null names properly.
4. Price range filter: test equal, below, and above boundary values.
5. Active filter with both true and false; verify null means no filter.
6. Combined AND and OR groups: check logical grouping/precedence.
7. `countMatching` equals the number of items returned by `search` when data is unchanged.
8. `existsMatching` is accurate for both matching and non-matching cases.
9. Sorting and pagination: verify tie-breaker, offset, limit, and data changing between calls.
10. Misconfigured query engine: verify integration tests detect incompatible criteria.

Unit tests for `ProductPredicates` validate each condition independently. Integration tests should initialize the actual repository fragment, `KeyValueOperations`, adapter, and query engine to verify the entire query path.

## Conclusion

Custom repository fragments bundle domain queries with multiple optional filters into a clean API. The implementation constructs a Predicate from present conditions, combines AND/OR according to domain rules, wraps it in `KeyValueQuery`, and invokes `find`, `count`, or `exists` via `KeyValueOperations`. Configure a query engine that understands Predicates, validate filters, verify sorting/paging, and evaluate cost on the actual adapter. When querying needs outgrow the Map adapter, you can keep the fragment as the domain boundary and replace the implementation with a better-suited backend.
