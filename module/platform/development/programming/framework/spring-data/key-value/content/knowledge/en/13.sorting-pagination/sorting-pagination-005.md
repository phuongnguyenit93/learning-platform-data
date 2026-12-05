# Role of SortAccessor and Property Comparators

In Spring Data KeyValue, `Sort` describes the order the application wants to receive, while `Comparator` is the component that performs the comparison between two entities. `SortAccessor` sits between these two parts: it reads the sort configuration from `KeyValueQuery` and converts that configuration into a form usable by `QueryEngine`.

This separation allows the same sort intent to be translated in a way suited to the query engine. With the default SpEL-based flow, Spring Data KeyValue creates a `SpelPropertyComparator`. When using an accessor based on Spring Data `PropertyPath`, the comparator can read values along a property path without interpreting the path via SpEL.

## Sort and Comparator Solve Two Different Problems

`Sort` is a declarative description consisting of one or more `Sort.Order` instances. Each order specifies a property, ascending/descending direction, and options such as case sensitivity or null value handling. For example:

~~~java
Sort sort = Sort.by(
        Sort.Order.asc("category.name"),
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
);
~~~

This snippet requests sorting by ascending category name, descending price, and ascending ID. The order of `Sort.Order` instances determines priority: subsequent criteria are only used when preceding criteria yield equal values.

`Comparator<T>` is a Java contract that takes two objects and returns a negative number, positive number, or 0 to represent relative order. It must extract the value from each entity for the requested property, compare the two values, and apply the sort direction. `Sort` does not read properties by itself, and `Comparator` does not know on its own which sort configuration needs to be executed.

## Where Does SortAccessor Sit in the Query Flow?

`KeyValueQuery` holds the criteria and can carry a `Sort` object. When the template passes the query down to the query engine, the sort accessor reads that sort portion and converts it into the representation expected by the query engine.

~~~mermaid
flowchart TD
    A["Sort.by(...)"] --> B["KeyValueQuery.setSort(...)"]
    B --> C["SortAccessor.resolve(query)"]
    C --> D["Comparator or sort representation"]
    D --> E["QueryEngine"]
    E --> F["Sort matching entities"]
    F --> G["Returned result"]
~~~

The interface has the general form:

~~~java
public interface SortAccessor<T> {
    T resolve(KeyValueQuery<?> query);
}
~~~

The type `T` represents the converted result used by the query engine. Built-in Spring Data KeyValue accessors return `Comparator<?>`. If the query does not declare a `Sort`, `resolve(query)` returns `null`, indicating no sort comparator was specified.

Because `SortAccessor` does not force every query engine to use the same representation type, a custom adapter or query engine can translate `Sort` into a backend-specific format. One backend might push sorting down to native commands; an in-memory adapter might need a comparator to sort already-read objects.

## Two Built-In Accessors

Spring Data KeyValue provides two notable implementations:

| Accessor | Created Comparator | How Properties Are Read |
|---|---|---|
| `SpelSortAccessor` | `SpelPropertyComparator` | Uses Spring Expression Language expressions |
| `PathSortAccessor` | `PropertyPathComparator` | Uses Spring Data `PropertyPath` to fetch values |

`SpelSortAccessor` takes a `SpelExpressionParser`. When resolving sort, it creates a comparator capable of evaluating property paths via SpEL. This fits the SpEL query engine and is also the sorting approach described in the default Template configuration.

`PathSortAccessor` is provided starting from Spring Data KeyValue 3.1.10. It creates a comparator based on `PropertyPath`, i.e., a property path parsed according to Spring Data rules. This approach is useful when the query engine wants to read properties using Spring Data's property path mechanism.

Do not swap accessors simply because a class name looks appealing. The accessor must be compatible with the query engine executing the query. If the query engine expects a different representation, misconfiguring the accessor can cause sorting to be skipped or make queries fail.

## SpelPropertyComparator: Comparing via SpEL Expressions

`SpelPropertyComparator<T>` implements `Comparator<T>` and uses `SpelExpression` to read values along a property path. The constructor takes the property path and a `SpelExpressionParser`:

~~~java
import org.springframework.data.keyvalue.core.SpelPropertyComparator;
import org.springframework.expression.spel.standard.SpelExpressionParser;

Comparator<Product> byPrice =
        new SpelPropertyComparator<Product>(
                "price",
                new SpelExpressionParser()
        ).asc();
~~~

The comparator can set direction with `asc()` or `desc()`; `nullsFirst()` and `nullsLast()` describe null value placement. In typical applications, you do not need to instantiate comparators manually if the query engine is already configured with `SpelSortAccessor`; `Sort` in the query is enough for the engine to create the appropriate comparator.

SpEL also supports nested paths. For example, `category.name` reads `name` from the `Category` object referenced by the `Product` entity. When using SpEL for sorting, Spring Data KeyValue documentation requires entities to have getters and setters for accessed properties. Check both root properties and properties on nested objects.

## PropertyPathComparator: Comparing via PropertyPath

`PropertyPathComparator<T>` also implements `Comparator<T>`, but fetches values along a `PropertyPath` and compares those two values. Example creating a comparator for a nested path:

~~~java
import org.springframework.data.keyvalue.core.PropertyPathComparator;

Comparator<Product> byCategoryName =
        new PropertyPathComparator<Product>("category.name").asc();
~~~

This comparator provides `asc()`, `desc()`, `nullsFirst()`, and `nullsLast()` options. It focuses on resolving property paths using Spring Data rather than constructing SpEL expressions for paths.

The property path must be valid for the entity type. For the path `category.name`, `Product` must have a `category` property, that property's type must have a `name` property, and compared values must be compatible. Invalid paths or incomparable values can cause sorting to fail when the comparator executes.

## Applying Sort to KeyValueTemplate

When using `KeyValueTemplate`, the application specifies ordering on `KeyValueQuery`, then passes the query and entity type to operations:

~~~java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("active == true");

query.setSort(Sort.by(
        Sort.Order.asc("category.name"),
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
));

List<Product> products = operations.find(query, Product.class);
~~~

Here, criteria select active products; sort determines the order of the result set. Without customizing the query engine, the Template API handles sorting via `SpelPropertyComparator` created from the `Sort` part. Therefore, getters and setters are required for properties accessed by SpEL.

Sort can be set directly using `Sort.by`, by chaining multiple orders, or passed through repository APIs with a `Sort` parameter. Regardless of the approach, the final order still depends on the accessor, query engine, and adapter capabilities.

## Configuring SortAccessor for Map Repositories

`@EnableMapRepositories` has a `sortAccessor` attribute to configure the accessor used when sorting results. This attribute has been available since version 3.1.10:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;
import org.springframework.data.keyvalue.core.PathSortAccessor;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.catalog",
        sortAccessor = PathSortAccessor.class
)
public class MapRepositoryConfiguration {
}
~~~

This example selects `PathSortAccessor` for the Map repository configuration. The query engine factory must use the configured accessor; when both a query engine factory and a sort accessor are configured, Spring Data passes that accessor into query engine creation. If using a custom query engine configuration, confirm that your factory actually accepts and uses the accessor.

For a manually constructed Template, you can configure the query engine with a suitable accessor. For instance, `SpelQueryEngine` has a constructor taking `SortAccessor`; `SpelSortAccessor` has a constructor taking `SpelExpressionParser`. Choose a matching engine/accessor pair instead of arbitrarily mixing implementations.

## Sort Direction, Multiple Properties, and Tie-Breakers

Each `Sort.Order` can declare an ascending or descending direction. Multiple orders are applied in priority order:

~~~java
Sort sort = Sort.by(
        Sort.Order.desc("priority"),
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);
~~~

This example puts higher priorities first, then older creation timestamps first, and finally uses ascending ID to break ties among remaining equal records. A unique secondary criterion gives results a total order, which is especially useful when combined with pagination.

If sorting only by `priority`, two entities with the same priority may have an undefined relative order. Do not rely on Map iteration order to break ties. Add a unique property such as ID as the final order.

## Null Values and Comparable Data Types

The comparator needs to know how to handle a `null` property value. Spring Data KeyValue provides `nullsFirst()` and `nullsLast()` on property comparators; `Sort.Order` can also express null-handling hints. Test on the actual accessor and adapter because different backends may interpret nulls in their own ways.

Extracted property values must also be comparable. For example:

- Prices should use numeric types such as `BigDecimal`; avoid storing numbers as strings and comparing lexicographically.
- Dates and times need a consistent time type and unified timezone convention.
- Strings require clear specification of case sensitivity and locale rules if ordering affects business logic.
- Nested properties must handle null intermediate objects.

If the accessor uses SpEL, check getters/setters and property paths. If using PropertyPath, verify the path resolves properly against Spring Data metadata. Do not assume that constructing a `Sort` means every path is valid.

## SortAccessor and Performance

The sort accessor only converts the sort description into a comparator or another representation; it does not create indexes and does not decide where the backend sorts. The query engine together with the adapter determines execution.

With the basic Map adapter, data typically resides in a `ConcurrentHashMap`-backed Map. A Map does not guarantee iteration order by entity property. When sorting is required, the query engine may have to inspect matching entities and compare them in memory. Cost depends on the number of elements, number of sort criteria, and how the comparator reads properties.

With a backend capable of native sorting, the adapter can push the request down to the backend to leverage indexes or native sorting mechanisms. Thus, you cannot infer backend sorting cost solely from the fact that the application uses the same `Sort` interface.

Some practical guidelines:

1. Only sort on properties that have business meaning and are necessary for the result.
2. Use ID or a unique key as the final criterion if stable ordering is needed.
3. Limit sorting by deeply nested paths when the keyspace is large.
4. Test nulls, inconsistent data types, and null intermediate objects.
5. Measure time and memory on data volumes close to production.
6. If dynamic sorting comes from requests, map to an allowed property list instead of converting raw input strings directly into property paths.

## Testing SortAccessor and Comparators

Separate comparator unit tests from query engine integration tests:

| Scope | What to Test |
|---|---|
| Single comparator | Two distinct values are compared in the right direction |
| Multiple criteria | Secondary criterion is only used when primary criterion is equal |
| Nested property | Paths like `category.name` are read accurately |
| Nulls | Null values appear first/last as configured |
| No Sort | Accessor returns null and query has no sorting requirement |
| SpEL accessor | Getters/setters and SpEL paths work with real entities |
| Path accessor | PropertyPath resolves against the domain type |
| Query engine | Engine receives the expected comparator/representation from accessor |
| Adapter | Actual result order matches expectations on the backend in use |

Example test data for sorting `price ASC, id ASC`:

| ID | Price | Expected Position |
|---|---:|---:|
| P-01 | 100 | 1 |
| P-03 | 100 | 2 |
| P-02 | 150 | 3 |

Two products with the same price are ordered next by ID. If tests only contain distinct prices, they will fail to catch a missing tie-breaker.

A unit test for `PropertyPathComparator` or `SpelPropertyComparator` verifies comparison at the Java level. Integration tests must verify that `SortAccessor` was actually used by the query engine and that the adapter returns results in the right order. Do not use results from one adapter to conclude all adapters behave identically.

## Summary

`Sort` describes ordering; `SortAccessor` translates that description into a form the query engine understands; the comparator reads properties and determines order between two entities. `SpelSortAccessor` creates `SpelPropertyComparator`, whereas `PathSortAccessor` creates a comparator based on `PropertyPath`. Choose an accessor compatible with the query engine, verify property paths and value types, define nulls and tie-breakers clearly, and test on the actual adapter.

## References

- [Spring Data KeyValue - Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [SortAccessor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SortAccessor.html)
- [SpelSortAccessor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SpelSortAccessor.html)
- [PathSortAccessor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/PathSortAccessor.html)
- [SpelPropertyComparator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SpelPropertyComparator.html)
- [PropertyPathComparator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/PropertyPathComparator.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
