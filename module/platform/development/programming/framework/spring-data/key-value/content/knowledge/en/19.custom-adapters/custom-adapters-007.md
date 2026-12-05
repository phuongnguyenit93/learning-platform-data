# Integrating a QueryEngine with Compatible Criteria and Sort Types

In Spring Data KeyValue, `KeyValueQuery` describes search criteria, sort order, offset, and the number of elements to retrieve. `QueryEngine` receives that information and executes the query on `KeyValueAdapter`. When building a custom adapter or query engine, it is crucial that the criteria type and sort type match in all three places: the query object, the resolving accessors, and the executing engine.

For example, a query may hold a Java `Predicate<Product>` with sorting resolved to a `Comparator<?>`. If the engine declares its criteria type as `InventoryCriteria` while the query contains a `Predicate<Product>`, the accessor cannot resolve the condition properly. Similarly, if the engine expects `Comparator<?>` while the sort accessor returns another representation, sorting cannot be executed properly.

## Components in the Query Path

| Component | Role |
|---|---|
| `KeyValueQuery<T>` | Carries criteria, `Sort`, offset, and row limit |
| `CriteriaAccessor<T>` | Reads and converts criteria from the query into the type the engine needs |
| `SortAccessor<T>` | Reads `Sort` and converts it into the sort type the engine needs |
| `QueryEngine<ADAPTER, CRITERIA, SORT>` | Combines adapter, criteria type, and sort type to execute the query |
| `KeyValueAdapter` | Abstracts read/write operations on the key–value store |
| `AbstractKeyValueAdapter` | Base class holding a QueryEngine and delegating find/count to it |
| `QueryEngineFactory` | Creates QueryEngine instances in repository configuration |

Processing flow:

~~~mermaid
flowchart TD
    A["KeyValueQuery<?>"] --> B["CriteriaAccessor.resolve"]
    A --> C["SortAccessor.resolve"]
    B --> D["CRITERIA"]
    C --> E["SORT"]
    D --> F["QueryEngine"]
    E --> F
    G["KeyValueAdapter"] --> F
    F --> H["execute(criteria, sort, offset, rows, keyspace)"]
    H --> I["Result"]
~~~

`QueryEngine` is the base class that extracts query properties and invokes specialized execution methods. It has three generic parameters:

- `ADAPTER extends KeyValueAdapter`: the adapter type accessed by the engine.
- `CRITERIA`: the criteria type after resolution.
- `SORT`: the sort type after resolution.

These three parameters form the engine's type contract. When designing an engine, choose them based on how the adapter reads data and how criteria/sort are represented.

## CriteriaAccessor: Resolving Conditions

`CriteriaAccessor<T>` has the method `resolve(KeyValueQuery<?> query)`. It reads `query.getCriteria()` and can convert criteria into the type expected by the query engine. The return value may be null if the query has no criteria. If the criteria are invalid for the accessor, the implementation can throw `IllegalArgumentException`.

For example, if a query engine uses Java Predicates, the resolved criteria must be `Predicate<?>`. `PredicateQueryEngine` already provides the corresponding mechanism. For custom domain criteria, write an accessor that checks the type and returns the right object:

~~~java
public record InventoryCriteria(String warehouse, int minimumStock) {

    public boolean matches(Inventory inventory) {
        return warehouse.equals(inventory.getWarehouse())
                && inventory.getAvailable() >= minimumStock;
    }
}
~~~

An accessor for custom criteria can be implemented as follows:

~~~java
import org.springframework.data.keyvalue.core.CriteriaAccessor;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public final class InventoryCriteriaAccessor
        implements CriteriaAccessor<InventoryCriteria> {

    @Override
    public InventoryCriteria resolve(KeyValueQuery<?> query) {
        Object criteria = query.getCriteria();

        if (criteria == null) {
            return null;
        }

        if (criteria instanceof InventoryCriteria inventoryCriteria) {
            return inventoryCriteria;
        }

        throw new IllegalArgumentException(
                "Expected InventoryCriteria but got "
                        + criteria.getClass().getName()
        );
    }
}
~~~

Checking the type directly inside the accessor catches incompatible configurations at the query boundary. Do not blindly cast `Object` to the expected criteria type; the failure would occur later during execution and be harder to trace.

## SortAccessor: Resolving Sort Order

`SortAccessor<T>` reads `query.getSort()` and can convert `Sort` into the representation used by the engine. If the query has no sort, `resolve(query)` returns null.

Spring Data KeyValue includes two common built-in accessors:

| Accessor | Returned sort type | How it works |
|---|---|---|
| `SpelSortAccessor` | `Comparator<?>` | Creates `SpelPropertyComparator` to read properties via SpEL |
| `PathSortAccessor` | `Comparator<?>` | Creates `PropertyPathComparator` to read properties via Spring Data PropertyPath |

`PathSortAccessor` has been available since Spring Data KeyValue 3.1.10. If older versions must be supported, check available APIs and pick a compatible accessor.

Example using `PathSortAccessor`:

~~~java
import java.util.Comparator;

import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.SortAccessor;

SortAccessor<Comparator<?>> sortAccessor = new PathSortAccessor();
~~~

If the engine declares its sort type as `Comparator<?>`, the accessor must return a compatible comparator. If you want the engine to use a custom sort structure, write `SortAccessor<CustomSort>` and have the engine accept `CustomSort`.

Sort is only a sorting request. The accessor does not guarantee that the backend has indexes or native sorting capabilities. The query engine/adapter decides whether to sort in memory or push the request down to the data store.

## QueryEngine: Generic Contract and Execution Entry Points

The base class has the following structure:

~~~java
public abstract class QueryEngine<
        ADAPTER extends KeyValueAdapter,
        CRITERIA,
        SORT
> {

    protected QueryEngine(
            CriteriaAccessor<CRITERIA> criteriaAccessor,
            SortAccessor<SORT> sortAccessor
    ) {
        // Initialize both accessors.
    }

    public abstract Collection<?> execute(
            CRITERIA criteria,
            SORT sort,
            long offset,
            int rows,
            String keyspace
    );

    public abstract long count(CRITERIA criteria, String keyspace);
}
~~~

This is an abbreviated signature showing the type relationships; in real implementations, extend the constructor and methods of `QueryEngine` from the Spring Data KeyValue version in use. The engine also has `execute` overloads accepting `KeyValueQuery`, resolving criteria/sort automatically and forwarding offset, rows, and keyspace to the execution method.

The snippet above describes the API signature, not a `QueryEngine` class that the application should rewrite. When creating a custom engine, extend the framework class and implement the two abstract methods matching your chosen generic parameters.

The two core execution methods mean:

- `execute(criteria, sort, offset, rows, keyspace)` returns the values matching the criteria, with sort and result limits applied.
- `count(criteria, keyspace)` counts the values matching criteria. Counting does not apply offset, rows, or sort.

In a custom engine, ensure a sound processing order: filter by criteria, sort if sort is present, and only then apply offset and rows. Applying limits before sorting causes page results not to reflect the ordering of the full dataset.

## Pairing Compatible Types

Example with `PredicateQueryEngine`:

~~~java
import java.util.Comparator;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.map.MapKeyValueAdapter;

KeyValueAdapter adapter = new MapKeyValueAdapter(
        ConcurrentHashMap.class,
        new PredicateQueryEngine(new PathSortAccessor())
);
~~~

In this configuration:

| Position | Type |
|---|---|
| Criteria inside `KeyValueQuery` | `java.util.function.Predicate<?>` |
| Criteria handled by engine | `Predicate<?>` |
| Sort accessor | `PathSortAccessor` |
| Sort received by engine | `Comparator<?>` |

The types match: `PredicateQueryEngine` is a `QueryEngine<KeyValueAdapter, Predicate<?>, Comparator<?>>`. `PathSortAccessor` returns a comparator matching the sort parameter. If sort is omitted from the query, the accessor returns null and the engine skips query-requested sorting.

To use SpEL criteria together with a property-path comparator, you can configure `SpelQueryEngine` with the sort accessor:

~~~java
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.SpelQueryEngine;

SpelQueryEngine queryEngine = new SpelQueryEngine(new PathSortAccessor());
~~~

Here the criteria must still be a SpEL expression/criteria understood by `SpelQueryEngine`; replacing the sort accessor does not change the criteria type. Criteria and sort are two separate contracts that can be customized independently, but each part must be compatible with the engine.

## Creating a QueryEngine with Custom Criteria

When a query cannot be suitably expressed via Predicate or SpEL, you can create custom domain criteria and a specialized query engine. For example, `InventoryCriteria` above combined with a property-path comparator:

With the template, callers can pass custom criteria directly inside `KeyValueQuery`:

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<InventoryCriteria> query = new KeyValueQuery<>(
        new InventoryCriteria("WH-A", 5)
);
query.setSort(Sort.by(
        Sort.Order.asc("available"),
        Sort.Order.asc("id")
));

Iterable<Inventory> matches = operations.find(query, Inventory.class);
~~~

This example works only when the adapter backing `operations` is configured with `InventoryQueryEngine` and a sort accessor returning a compatible comparator. If the template uses the default SpEL engine, `InventoryCriteria` will not be handled as intended.

~~~java
import java.util.Collection;
import java.util.Comparator;

import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.QueryEngine;

public final class InventoryQueryEngine
        extends QueryEngine<KeyValueAdapter, InventoryCriteria, Comparator<?>> {

    public InventoryQueryEngine() {
        super(new InventoryCriteriaAccessor(), new PathSortAccessor());
    }

    @Override
    public Collection<?> execute(
            InventoryCriteria criteria,
            Comparator<?> sort,
            long offset,
            int rows,
            String keyspace
    ) {
        // Fetch values in the keyspace via getRequiredAdapter().
        // Filter values using criteria.matches(...).
        // If sort != null, sort using the resolved Comparator.
        // Then apply offset and rows, and return a Collection.
        throw new UnsupportedOperationException("Implement storage execution");
    }

    @Override
    public long count(InventoryCriteria criteria, String keyspace) {
        // Count values matching criteria in the keyspace.
        throw new UnsupportedOperationException("Implement storage count");
    }
}
~~~

This is a skeleton demonstrating the generic contract; reading values, filtering, sorting, and pagination must be implemented for your actual adapter. `getRequiredAdapter()` supplies the adapter registered with the engine. For backends with native queries, the engine can translate criteria and sort into native queries instead of loading all values into the JVM.

When a custom engine uses `KeyValueAdapter` as its generic parameter, it can work with multiple adapters as long as the operations called by the engine are supported. If the engine requires a specialized API, declare the concrete adapter type and implement the corresponding adapter; do not cast to an unguaranteed implementation.

## Registering an Engine via MapKeyValueAdapter

`MapKeyValueAdapter` provides a constructor accepting a query engine:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new InventoryQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

When using the constructor taking a `QueryEngine`, the adapter uses that engine for find/count operations. The default constructor of `MapKeyValueAdapter` uses `ConcurrentHashMap` as the backing Map; if no custom engine is passed, `AbstractKeyValueAdapter` defaults to `SpelQueryEngine`.

## When Building a Custom Adapter

`KeyValueAdapter` defines basic storage operations such as `put`, `get`, `delete`, `contains`, `count(keyspace)`, `getAllOf`, `entries`, `deleteAllOf`, and `clear`. The adapter maps these operations to the data store's native API.

`AbstractKeyValueAdapter` holds a `QueryEngine` and provides query implementations `find`/`count(KeyValueQuery, keyspace)` by delegating to the engine. A custom adapter can extend this class, pass the engine via `super(queryEngine)`, and implement the backend primitives. The engine accesses the registered adapter via `getRequiredAdapter()`.

If `null` is passed as the query engine to `AbstractKeyValueAdapter`'s constructor, the base class falls back to the default `SpelQueryEngine`. Therefore, when an adapter requires custom criteria, you must pass the corresponding engine rather than expecting the base class to infer the criteria type.

An engine may call general APIs such as `getAllOf(keyspace)` and filter/sort in the JVM. For backends with native queries, the engine can translate criteria and sort into server-side queries to leverage indexes and limit transferred data. Choose the implementation based on the backend's real capabilities, not just generic types.

## Registering QueryEngineFactory for Repositories

When repository infrastructure needs to instantiate an engine, `QueryEngineFactory` can be used. The factory provides a `create()` method returning a `QueryEngine<?, ?, ?>`:

~~~java
import org.springframework.data.keyvalue.core.QueryEngine;
import org.springframework.data.keyvalue.core.QueryEngineFactory;

public final class InventoryQueryEngineFactory implements QueryEngineFactory {

    @Override
    public QueryEngine<?, ?, ?> create() {
        return new InventoryQueryEngine();
    }
}
~~~

For Map Repositories, the factory can be registered via `@EnableMapRepositories`; the `queryEngineFactory` attribute has been available since Spring Data KeyValue 3.3.1:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.inventory",
        queryEngineFactory = InventoryQueryEngineFactory.class
)
public class InventoryRepositoryConfiguration {
}
~~~

The factory and query creator must produce compatible criteria. `@EnableMapRepositories` defaults to `PredicateQueryCreator`, meaning derived query methods generate `Predicate`-typed criteria. If a custom engine expects `InventoryCriteria`, configure a matching `queryCreator` to produce that criteria type; changing `queryEngineFactory` alone is not enough. If derived queries are not needed, you can call `KeyValueOperations` directly with `KeyValueQuery<InventoryCriteria>`.

## Compatibility Between QueryCreator and QueryEngine

Repository derived queries introduce an additional component that builds criteria from method names:

| Component | Output that must align |
|---|---|
| `QueryCreator` | Produces criteria of a defined type |
| `KeyValueQuery` | Holds those criteria |
| `CriteriaAccessor` | Resolves the exact criteria type |
| `QueryEngine` | Receives the exact resolved criteria type |
| `SortAccessor` | Returns the exact sort type declared by the engine |

For example, if `QueryCreator` produces `Predicate<Product>`, `CriteriaAccessor` must return Predicate and the engine must handle Predicate. If criteria should be `InventoryCriteria`, a custom query creator must construct this object; both the accessor and the engine must declare `InventoryCriteria`.

Do not configure a query creator and engine independently without verifying their input/output types. Mismatch errors typically surface only at query execution time, even though the application may start up cleanly.

## Verification Workflow for a New Integration

Before shipping a custom query engine into an application, verify each step in order:

1. **Criteria type:** identify the criteria type placed in `KeyValueQuery`.
2. **Criteria accessor:** confirm the accessor returns the right type, handles null, and rejects invalid criteria.
3. **Sort type:** determine whether the engine expects `Comparator<?>` or a custom representation.
4. **Sort accessor:** confirm compatible return type and behavior when the query has no sort.
5. **Query engine:** verify generics `ADAPTER, CRITERIA, SORT` along with `execute` and `count` signatures.
6. **Adapter:** confirm the adapter is wired with the engine and the engine accesses the right keyspace.
7. **Repository query creator:** if using derived queries, ensure the query creator produces the right criteria type.
8. **Pagination:** filter, sort, and only then apply offset and rows.
9. **Count:** count all elements matching criteria without applying page limits.
10. **Error path:** test wrong criteria types, non-existent sort properties, and backend errors.

## Test Matrix

| Scenario | Expected verification outcome |
|---|---|
| Query with no criteria | Engine applies designed default semantics |
| Query with valid criteria type | Accessor returns the right object and filtering is accurate |
| Query with wrong criteria type | Accessor fails clearly without a late ClassCastException |
| Query with no Sort | Sort accessor returns null; engine performs no unintended sorting |
| Query with Sort | Comparator/representation is applied in the right direction and property |
| Non-existent sort property | Error is detected with a helpful message |
| Offset and rows | Results return the exact page after filtering and sorting |
| Count with offset/rows | Count still reflects total matching elements, not page size |
| Query via Repository | QueryCreator, accessor, and engine share the same criteria type |
| Query via Template | KeyValueOperations forwards KeyValueQuery to the right adapter/engine |

Include dedicated unit tests for the criteria accessor and sort accessor, unit tests for the engine's filtering/sorting algorithm, and integration tests wiring the adapter, template, and repositories just like deployment configuration.

## Common Integration Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| `IllegalArgumentException` when resolving criteria | Criteria do not match the type expected by the accessor | Check `KeyValueQuery.getCriteria()` and QueryCreator |
| `ClassCastException` inside engine | Generic criteria/sort declarations do not match runtime values | Align all three generic parameters with both accessors |
| Sort has no effect | Query has no Sort or accessor is ignored by the engine | Check `setSort`, SortAccessor, and wiring |
| Sorting by the wrong property | Property path or SpEL cannot access the field | Verify getters, path, and comparator |
| Derived query fails while template query works | Repository QueryCreator produces different criteria than direct usage | Configure a compatible queryCreator |
| Query works but is slow | Engine filters/sorts all values in memory | Use native backend queries, indexes, or data limits |
| Count differs from paged size | Count and find may run at different times; count ignores paging | Use snapshots/transactions if business logic requires identical state |

## Conclusion

A sound QueryEngine integration keeps criteria and sort types consistent from `KeyValueQuery`, through `CriteriaAccessor` and `SortAccessor`, into the generics and execution methods of `QueryEngine`. The adapter is responsible for supplying data; the engine is responsible for filtering, sorting, paging, and counting under the chosen contract. For repository derived queries, `QueryCreator` must also produce the right criteria type. Verify every type boundary and test both Template and Repository paths before adopting a custom adapter.

## References

- [QueryEngine API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/QueryEngine.html)
- [CriteriaAccessor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/CriteriaAccessor.html)
- [SortAccessor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SortAccessor.html)
- [QueryEngineFactory API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/QueryEngineFactory.html)
- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [AbstractKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
