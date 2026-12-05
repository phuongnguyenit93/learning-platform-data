# Connecting KeyValueQuery with the Corresponding QueryEngine

In Spring Data KeyValue, `KeyValueQuery` describes the query condition, while `QueryEngine` is responsible for interpreting that condition and executing it over data managed by `KeyValueAdapter`. These three components work together so that the same query API can operate across different types of storage backends.

The key point is that the criteria type carried by the query must be compatible with the configured QueryEngine. For example, a query containing a SpEL expression requires an engine that understands SpEL; a query containing a Predicate requires an engine that processes Predicates. Choosing a mismatched pair can prevent the query from executing or cause a runtime error.

## 1. Role of Each Component

| Component | Responsibility |
|---|---|
| `KeyValueQuery<T>` | Encapsulates query criteria, sorting, offset, and row limit |
| `QueryEngine<ADAPTER, CRITERIA, SORT>` | Translates criteria and sort into execution operations suitable for the adapter |
| `KeyValueAdapter` | Reads, writes, counts, and deletes data in the backing store |
| `KeyValueTemplate` | Provides the `KeyValueOperations` API, receives queries, and delegates operations to the adapter |
| `QueryCreator` | Builds queries from repository method names or Spring Data query structures |

`QueryEngine` is an abstract class with type parameters for the adapter, criteria, and sort. The engine reads information from `KeyValueQuery`, identifies the keyspace, applies the condition, ordering, and result limits, and returns the matching objects.

A direct query flow typically looks like this:

~~~mermaid
flowchart TD
    A[Application creates KeyValueQuery] --> B[KeyValueTemplate.find]
    B --> C[KeyValueAdapter.find]
    C --> D[QueryEngine]
    D --> E[Read criteria, sort, offset, rows]
    E --> F[Execute on keyspace]
    F --> G[(Backing store)]
    G --> H[Results by entity type]
    H --> I[Application]
~~~

In implementations based on `AbstractKeyValueAdapter`, the adapter holds a QueryEngine and delegates `find` and `count` operations to that engine. Therefore, engine configuration is usually done when creating the adapter or through repository configuration, depending on the integration path being used.

## 2. KeyValueQuery Encapsulates Criteria

`KeyValueQuery<T>` has a generic parameter `T` for the query criteria type, not the entity type. For queries using SpEL expressions, the criteria has type `String`:

~~~java
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
    new KeyValueQuery<>("lastname == 'targaryen'");
~~~

Here, the expression asks to find objects whose `lastname` property equals `targaryen`. The entity type is only passed when executing the query:

~~~java
Iterable<Person> people = operations.find(query, Person.class);
~~~

The `Person.class` type helps Spring Data resolve the keyspace and result type. The query itself does not carry information about a specific entity.

In addition to criteria, `KeyValueQuery` can hold sort, offset, and the number of rows to fetch:

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
    new KeyValueQuery<>("lastname == 'targaryen'");

query.setSort(Sort.by(Sort.Direction.DESC, "age"));
query.setOffset(0);
query.setRows(20);

Iterable<Person> people = operations.find(query, Person.class);
~~~

`offset` is the number of elements to skip; `rows` is the maximum number of elements to read. Negative values indicate no corresponding limit. The engine must support sorting and pagination according to its contract; do not assume every adapter implements them the same way.

## 3. Using SpELQueryEngine for SpEL Queries

When using `KeyValueTemplate` directly, the default engine typically used to handle queries is `SpELQueryEngine`. This engine interprets SpEL criteria inside `KeyValueQuery`.

Example entity with queryable properties:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String lastname;
    private int age;

    protected Person() {
    }

    public Person(String id, String lastname, int age) {
        this.id = id;
        this.lastname = lastname;
        this.age = age;
    }

    public String getId() {
        return id;
    }

    public String getLastname() {
        return lastname;
    }

    public void setLastname(String lastname) {
        this.lastname = lastname;
    }

    public int getAge() {
        return age;
    }

    public void setAge(int age) {
        this.age = age;
    }
}
~~~

Configuring the Map adapter explicitly with the SpEL engine:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
            ConcurrentHashMap.class,
            new SpelQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueOperations(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

Then you can execute a query:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class PersonFinder {

    private final KeyValueOperations operations;

    public PersonFinder(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Iterable<Person> findTargaryens() {
        KeyValueQuery<String> query =
            new KeyValueQuery<>("lastname == 'targaryen'");

        return operations.find(query, Person.class);
    }
}
~~~

With SpEL, properties being queried or used for sorting need appropriate getters and setters for the expression engine to access them. If an expression uses an incorrect property name or the entity lacks the required accessors, the query may fail to behave as expected.

The configuration above only illustrates using the Map adapter with the SpEL engine for template-based operations. When using a Map repository with the default query creator, see the next section to ensure the engine matches the type of query the repository generates.

## 4. PredicateQueryEngine in Map Repositories

Map repositories have a mechanism to generate queries from method names. In the modern default configuration, `PredicateQueryCreator` creates `Predicate`-based criteria; `PredicateQueryEngine` is the engine that processes Predicate-based queries.

Example repository:

~~~java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PersonRepository
        extends KeyValueRepository<Person, String> {

    List<Person> findByLastname(String lastname);

    List<Person> findByAgeGreaterThan(int age);
}
~~~

When calling `findByLastname("targaryen")`, Spring Data parses the method name and arguments, builds a Predicate-based query, and passes the query to the corresponding QueryEngine. The application does not need to manually construct `KeyValueQuery` for these derived queries.

Basic Map repository configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
class MapRepositoryConfiguration {
}
~~~

The default configuration already provides a matching query creator and engine pair. You only need to customize it when you have specific requirements for how queries are created or executed.

## 5. Customizing QueryEngineFactory and QueryCreator

When you need to change how a Map repository builds or executes queries, `@EnableMapRepositories` provides the `queryCreator` and `queryEngineFactory` attributes. These two settings must be compatible: whatever criteria type the QueryCreator produces, the QueryEngine must know how to handle it.

Example factory creating PredicateQueryEngine:

~~~java
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.keyvalue.core.QueryEngine;
import org.springframework.data.keyvalue.core.QueryEngineFactory;

public class PredicateQueryEngineFactory implements QueryEngineFactory {

    @Override
    public QueryEngine<?, ?, ?> create() {
        return new PredicateQueryEngine();
    }
}
~~~

Connecting the factory with the query creator:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.repository.query.PredicateQueryCreator;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    queryCreator = PredicateQueryCreator.class,
    queryEngineFactory = PredicateQueryEngineFactory.class
)
class PredicateMapRepositoryConfiguration {
}
~~~

The factory is configured via the annotation; according to the `QueryEngineFactory` contract, an implementation requires a no-arg constructor or a constructor accepting `SortAccessor` when configuring a corresponding sort accessor. The example above explicitly pairs `PredicateQueryCreator` with `PredicateQueryEngine`.

If you switch the query creator to one that produces SpEL criteria while still using PredicateQueryEngine, the two components will be incompatible. Conversely, the SpEL engine cannot automatically interpret a Java Predicate without corresponding support.

There is no need to create a custom factory just to repeat the default. Keep the configuration simple when existing query methods meet your needs, and only change the engine once you have clearly identified the criteria type, sort, and behavior you need to support.

## 6. Distinguishing Template Queries and Repository Queries

Both query paths share an adapter, but they create queries differently:

| Aspect | KeyValueTemplate | Map Repository |
|---|---|---|
| Query creation | The application creates `KeyValueQuery` directly | Spring Data creates queries from method names or the configured query mechanism |
| Typical criteria type | SpEL expression in `KeyValueQuery<String>` | Predicate from `PredicateQueryCreator` |
| Corresponding engine | `SpELQueryEngine` | `PredicateQueryEngine` |
| Call site | `operations.find(query, Person.class)` | `repository.findByLastname(...)` |
| Level of control | Direct control over criteria, sort, offset, and rows | Clean business-oriented API and repository methods |

Do not construct a SpEL query string and pass it to an engine that only processes Predicates. Determine where the query is created before choosing the engine.

## 7. Execution Limitations and Performance

QueryEngine unifies how queries are interpreted, but it does not automatically turn a Map into an indexed database. Performance depends on the adapter and how the engine scans data:

- **Data scanning:** The Map adapter may have to iterate over elements in the keyspace to evaluate conditions. Cost increases with the number of elements.
- **Sorting:** Without an appropriately ordered data structure, the engine may have to sort results after reading them.
- **Pagination:** A large offset may still require iterating past many elements before returning the requested rows.
- **Property access:** SpEL requires appropriate accessors; expression evaluation also has its own overhead.
- **Native features:** Adapters for external stores can use their own QueryEngine to leverage native query capabilities, but they only support the operators the store provides.

For frequently executed SpEL queries, you can consider enabling expression compilation with the JVM option `-Dspring.expression.compiler.mode=IMMEDIATE`. Measure performance before and after the change in the target environment. Do not enable this optimization simply because a query feels slow if the primary cause is scanning the entire Map.

If the system needs large-scale filtering, joins, aggregations, or complex indexing, evaluate dedicated adapters and stores instead of adding too much logic inside a Map QueryEngine.

## 8. Common Configuration Mistakes

**Incompatible QueryCreator and QueryEngine.** The QueryCreator generates a Predicate while the engine only understands SpEL, or vice versa. Check the criteria type produced by the creator and accepted by the engine.

**Misusing the query string.** `KeyValueQuery<String>` with SpEL is not the same type as `KeyValueQuery<Predicate<?>>`. The generic type reflects the criteria, not the entity.

**Missing getters/setters when using SpEL.** The query or sort cannot access properties. Add accessors as required by mapping/SpEL.

**Confusing QueryEngine with KeyValueTemplate.** The template provides the operations API; the adapter holds and delegates queries to the appropriate engine. Do not configure an engine by passing it to the `KeyValueTemplate` constructor if the API you are using does not have such a constructor.

**Assuming queries always use indexes.** A query that runs does not mean it executes via an index. Measure record counts, sorting, and offsets using data close to production conditions.

## 9. Query and Engine Connection Checklist

- [ ] Identify whether the query is created directly with a Template or from a Repository method.
- [ ] Identify the criteria type: SpEL, Predicate, or an adapter-specific format.
- [ ] Select a QueryEngine capable of handling that exact criteria type.
- [ ] For adapters extending `AbstractKeyValueAdapter`, configure the engine through the adapter.
- [ ] For Map repositories, pair a compatible `queryCreator` and `queryEngineFactory`.
- [ ] Pass the right entity type when calling `find`, `count`, or `exists`.
- [ ] Check getters/setters if using SpEL for queries or sorting.
- [ ] Test sorting, offset, and rows on the actual adapter.
- [ ] Measure performance with the expected keyspace size.

When `KeyValueQuery` is properly connected to `QueryEngine`, the application separates condition description from store execution. The template provides the direct query API, the repository generates queries from methods, and the adapter connects the engine to the data; each component has a clear responsibility and can be swapped as storage needs evolve.
