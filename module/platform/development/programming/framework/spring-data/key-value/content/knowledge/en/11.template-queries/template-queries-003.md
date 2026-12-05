# Creating Conditions with Predicate and a Supporting Query Engine

Spring Data KeyValue allows wrapping a query condition in a KeyValueQuery and passing that condition to the QueryEngine used by the adapter. When the query engine supports java.util.function.Predicate, the application can write conditions using lambdas or method references, and then use KeyValueOperations to find, count, or check the existence of matching entities.

The critical point is that the condition type inside KeyValueQuery must be compatible with the query engine. PredicateQueryEngine handles queries containing a Java Predicate; SpELQueryEngine handles SpEL conditions. Writing a correctly typed Java lambda is not enough if the adapter is configured with an engine that only understands a different criteria format.

## Role of KeyValueQuery and QueryEngine

Each component has a distinct responsibility:

| Component | Role |
|---|---|
| Predicate&lt;T&gt; | Describes a condition returning true or false for an object |
| KeyValueQuery&lt;T&gt; | Encapsulates criteria along with sort, offset, and row limit options |
| QueryEngine | Interprets criteria and executes the query on the adapter |
| PredicateQueryEngine | Query engine that executes KeyValueQuery with Java Predicate criteria |
| KeyValueAdapter | Provides data in the keyspace to the query engine |
| KeyValueOperations | API for the application to call find, count, and exists |
| KeyValueTemplate | KeyValueOperations implementation that coordinates queries down to the adapter |

High-level processing flow:

~~~mermaid
flowchart TD
    A["Java Predicate"] --> B["KeyValueQuery"]
    B --> C["KeyValueOperations"]
    C --> D["KeyValueTemplate"]
    D --> E["KeyValueAdapter"]
    E --> F["PredicateQueryEngine"]
    F --> G["Read values in keyspace"]
    G --> H["Evaluate Predicate"]
    H --> I["Matching results"]
~~~

The query engine determines how criteria are interpreted. An adapter may provide a default query engine or be configured with a different one. Therefore, you must choose an engine that matches the criteria type produced by the application.

## Configuring an Adapter to Use PredicateQueryEngine

The following example configures MapKeyValueAdapter with PredicateQueryEngine, then creates a KeyValueTemplate and exposes the bean under the KeyValueOperations interface:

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

The constructor of MapKeyValueAdapter accepts the underlying Map type and the query engine. In this example, ConcurrentHashMap is the storage structure, while PredicateQueryEngine is the component that executes Predicate-based criteria. If you use a different adapter, check whether it supports or allows registering the corresponding query engine.

The Template API documentation describes SpELQueryEngine as the default choice when no custom query engine is configured. Consequently, when you want to pass a Java Predicate through KeyValueQuery, configure a compatible engine as shown above. Do not use a predicate lambda with an adapter configured only for SpEL criteria.

## Declaring a Sample Entity

Suppose the application manages products:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String category;
    private BigDecimal price;
    private boolean active;

    public String getId() {
        return id;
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

    // Constructors and setters are omitted.
}
~~~

The @KeySpace("products") metadata specifies the entity's namespace. When querying with Product.class, KeyValueTemplate uses the mapping metadata to identify the keyspace and returns only elements assignable to the requested type.

## Creating a Predicate with a Lambda

A Java Predicate takes an object and returns a boolean value. For example, to find active products in the books category whose price does not exceed a limit:

~~~java
import java.math.BigDecimal;
import java.util.function.Predicate;

Predicate<Product> criteria = product ->
        product.isActive()
        && "books".equals(product.getCategory())
        && product.getPrice().compareTo(new BigDecimal("500000")) <= 0;
~~~

You can break conditions into smaller reusable predicates and combine them using and, or, or negate:

~~~java
Predicate<Product> active = Product::isActive;
Predicate<Product> inBooks = product -> "books".equals(product.getCategory());
Predicate<Product> affordable =
        product -> product.getPrice().compareTo(new BigDecimal("500000")) <= 0;

Predicate<Product> criteria = active.and(inBooks).and(affordable);
~~~

This composition makes long conditions easier to read and allows testing each part individually. A predicate should focus on checking data and should not mutate entity state or perform side effects in business logic.

## Wrapping a Predicate in KeyValueQuery

After creating the condition, pass the predicate to the KeyValueQuery constructor:

~~~java
import java.util.function.Predicate;

import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<Predicate<Product>> query =
        new KeyValueQuery<>(criteria);
~~~

KeyValueQuery holds the criteria and also provides other query properties such as sort, offset, and maximum row count. The query's generic type reflects the criteria type that the query engine needs to process.

Next, use KeyValueOperations.find to retrieve matching products:

~~~java
Iterable<Product> products = operations.find(query, Product.class);
~~~

The result is an Iterable&lt;Product&gt;. If no elements match, the API returns an empty iterable. You can convert it to a List when the application needs indexed access or multiple passes, while keeping in mind the amount of data held in memory.

## Finding, Counting, and Checking Existence

A single query can be used for multiple purposes:

~~~java
Iterable<Product> matches = operations.find(query, Product.class);

long total = operations.count(query, Product.class);

boolean anyMatch = operations.exists(query, Product.class);
~~~

- find(query, Product.class) returns the entities matching the condition.
- count(query, Product.class) returns the number of entities matching the condition.
- exists(query, Product.class) indicates whether at least one matching entity exists.

If you only need to know whether results exist, use exists instead of fetching the entire list. If you need the count, use count instead of loading entities and counting them manually. All three operations accept the same KeyValueQuery type, avoiding redefining the condition in multiple places.

## Pagination and Sorting

KeyValueQuery provides skip, limit, and orderBy options. Example illustrating offset and limit:

~~~java
KeyValueQuery<Predicate<Product>> query =
        new KeyValueQuery<>(criteria)
                .skip(0)
                .limit(20);
~~~

Whether sorting can be applied depends on the configured sort accessor and query engine. If you need to sort by entity properties, verify that the adapter has a compatible sort accessor and test the results on the version in use. Do not assume every custom query engine supports the same sort style.

When paginating, choose a deterministic ordering and include a unique secondary criterion if multiple elements share the same sort value. Offset pagination can also shift results if data changes between calls. A Predicate only determines which elements match the condition; it does not create a stable snapshot across multiple pages.

## Direct Predicate vs. Repository Query Methods

Both approaches can rely on the Predicate mechanism while differing in how criteria are created:

| Usage | How Condition Is Created | Call Site |
|---|---|---|
| Direct Template | The application creates java.util.function.Predicate and wraps it in KeyValueQuery | operations.find(query, Product.class) |
| Map Repository derived query | PredicateQueryCreator parses the method name and parameters | repository.findByCategoryAndActiveTrue(...) |

Map repositories use PredicateQueryCreator by default to create conditions from method names. For example:

~~~java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByCategoryAndActiveTrue(String category);
}
~~~

The method name is parsed into property paths and conditions. The query engine must understand the criteria type produced by the query creator. If you customize QueryCreator or QueryEngine via @EnableMapRepositories, both components must be compatible; a mismatched criteria configuration can cause queries to fail at startup or execution time.

## Distinguishing Java Predicate from Querydsl Predicate

The name Predicate also appears in Querydsl, but that is a different API:

- java.util.function.Predicate&lt;T&gt; is the Java interface with a test(T) method, used directly with PredicateQueryEngine and KeyValueQuery.
- com.querydsl.core.types.Predicate is Querydsl's condition type, used with QuerydslPredicateExecutor and the QuerydslKeyValuePredicateExecutor integration.

Spring Data KeyValue's Querydsl integration uses CollQuery to apply predicates over collection-backed data. Template's PredicateQueryEngine and the Querydsl Predicate Executor are two different execution paths. Do not pass a Querydsl Predicate into a KeyValueQuery configured for java.util.function.Predicate without a compatible adapter layer or query engine.

## SpELQueryEngine and PredicateQueryEngine

| Criterion | SpELQueryEngine | PredicateQueryEngine |
|---|---|---|
| Criteria | Spring Expression Language expression | java.util.function.Predicate |
| How it's written | Expression string such as price <= 500000 | Lambda or method reference |
| Wrapping | KeyValueQuery&lt;String&gt; or corresponding SpEL criteria | KeyValueQuery&lt;Predicate&lt;Product&gt;&gt; |
| Usage requirement | Adapter with SpELQueryEngine | Adapter with PredicateQueryEngine |
| Key consideration | Accesses properties per SpEL rules, usually requiring getters/setters | Predicate must check the right object type and handle null explicitly |

SpEL example:

~~~java
KeyValueQuery<String> query =
        new KeyValueQuery<>("category == 'books' && active == true");

Iterable<Product> products = operations.find(query, Product.class);
~~~

Predicate example:

~~~java
Predicate<Product> criteria =
        product -> "books".equals(product.getCategory()) && product.isActive();

KeyValueQuery<Predicate<Product>> query = new KeyValueQuery<>(criteria);
Iterable<Product> products = operations.find(query, Product.class);
~~~

These two snippets express the same business intent using two different criteria types. Use only the form suited to the query engine registered on the adapter.

## Limitations and Performance Considerations

Predicates let you express conditions flexibly in Java, but they are not equivalent to queries pushed down to a backend like SQL. With the Map adapter, consider the cost of evaluating the predicate over the dataset in the keyspace and do not assume indexes exist for every property.

Some points to check:

1. **Keyspace size:** the more values a condition must inspect, the higher the query cost.
2. **Null safety:** getters may return null; the predicate must handle that explicitly before calling methods on the value.
3. **Data types:** use appropriate comparisons, such as BigDecimal.compareTo for currency rather than string comparison.
4. **Side effects:** avoid modifying objects or external state inside Predicate.test, because the query engine may evaluate it multiple times or in an unspecified order.
5. **Thread safety:** do not share a predicate holding mutable state across concurrent queries without proper synchronization.
6. **Sorting and paging:** verify the sort accessor, result ordering, and behavior when data changes between pages.
7. **Other backends:** dedicated query engines and adapters may have different optimizations or limits; always test against the real backend.

If the predicate is evaluated in-process over all values, a query returning only a few results may still have to inspect many entries. For large datasets or frequent queries, consider an adapter whose query engine leverages backend filtering/indexing, or a data model supporting more direct access.

## Testing Predicate Queries

Tests should include data covering both matching and non-matching cases:

| ID | Category | Price | Active | Expected Result |
|---|---|---:|---|---|
| P-01 | books | 120000 | true | Matches |
| P-02 | books | 650000 | true | Does not match because price exceeds limit |
| P-03 | games | 180000 | true | Does not match because category differs |
| P-04 | books | 200000 | false | Does not match because inactive |

Verify at least these cases:

1. find returns only P-01.
2. count returns 1.
3. exists returns true.
4. When the Predicate matches no items, find returns an empty iterable and exists returns false.
5. Null property values are handled according to the predicate's rules.
6. The configured query engine is PredicateQueryEngine; running the same query with SpELQueryEngine confirms the wrong criteria type is not mistakenly used.
7. If sorting or paging is used, verify ordering, offset, limit, and behavior when data changes between calls.

Integration tests should initialize the adapter, template, and mapping context just like the real runtime environment. A unit test that only tests the lambda does not prove that the query engine or keyspace configuration is correct.

## References

- [Template API - Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Map Repositories - Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [PredicateQueryEngine API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/PredicateQueryEngine.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)

## Conclusion

To query with a Predicate via the Template, create a java.util.function.Predicate, wrap it in KeyValueQuery, and invoke find, count, or exists through KeyValueOperations. The adapter must use PredicateQueryEngine or another query engine that understands that exact criteria type. Distinguish this Predicate from SpEL criteria and Querydsl Predicate, handle null explicitly, avoid side effects in lambdas, and test query costs at realistic data scales.
