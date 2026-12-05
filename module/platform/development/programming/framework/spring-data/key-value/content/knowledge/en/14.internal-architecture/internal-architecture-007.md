# CachingKeyValuePartTreeQuery and the Scope of Query Analysis Caching

In the `SPRING_DATA_KEY_VALUE` module, we explore entities, keyspaces, `KeyValueTemplate`, and repositories for key–value data, as well as practicing Map storage, querying, adapter extension, and in-memory data lifecycle management. A repository method such as `findByLastname(String lastname)` is translated into a query that the storage layer can execute. This process spans multiple layers: method metadata, the `PartTree` structure, the query creator, `KeyValueQuery`, `KeyValueOperations`, the query engine, and the adapter. `CachingKeyValuePartTreeQuery` is an implementation within that query-creation architecture layer.

The key distinction is between **caching for query creation** and **caching returned data**. Having `Caching` in the class name does not mean Spring Data KeyValue saves the entity list from a previous call and returns it on subsequent calls. The Javadoc describes this class as a `KeyValuePartTreeQuery` using a predetermined `AbstractQueryCreator`, capable of caching a query created once. This is an optimization on the query-creation path; data is still queried through the operations and adapter layers when the repository method is executed.

## 1. Where CachingKeyValuePartTreeQuery Fits

`CachingKeyValuePartTreeQuery` is located in the package:

```java
org.springframework.data.keyvalue.repository.query
```

This class:

- Extends `KeyValuePartTreeQuery`.
- Implements the `RepositoryQuery` contract through its superclass.
- Accepts a `QueryMethod`, `ValueExpressionDelegate`, `KeyValueOperations`, and an `AbstractQueryCreator` type at construction in the current API.
- Overrides `prepareQuery(Object[] parameters)` to apply the caching implementation's query preparation behavior.

The superclass `KeyValuePartTreeQuery` is responsible for creating and executing queries derived from `PartTree`. The superclass API exposes key entry points such as `createQuery(ParameterAccessor)`, `prepareQuery(...)`, `execute(Object[])`, `doExecute(...)`, and `getQueryMethod()`.

Do not treat `CachingKeyValuePartTreeQuery` as a repository that services call directly. Services call the repository interface; Spring Data creates a proxy and uses an appropriate `RepositoryQuery` to handle each query method.

## 2. Flow from Repository Method to Adapter

Suppose we have an entity and repository:

```java
@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstname;
    private String lastname;

    // Constructors, getters, and setters omitted.
}
```

```java
public interface PersonRepository
        extends CrudRepository<Person, String> {

    List<Person> findByLastname(String lastname);
}
```

When the application calls:

```java
List<Person> people = repository.findByLastname("Gierke");
```

The architectural processing flow can be visualized as follows:

```text
PersonRepository.findByLastname("Gierke")
                 |
                 v
Repository proxy / query lookup strategy
                 |
                 v
RepositoryQuery
(KeyValuePartTreeQuery or corresponding implementation)
                 |
                 v
PartTree + AbstractQueryCreator
                 |
                 v
KeyValueQuery
                 |
                 v
KeyValueOperations / KeyValueTemplate
                 |
                 v
QueryEngine
                 |
                 v
KeyValueAdapter
                 |
                 v
Keyspace store -> entity results
```

The steps have the following meaning:

1. **Repository proxy** receives the interface call and routes it to the query method resolved during repository configuration.
2. **Query lookup strategy** decides whether the method uses a pre-declared query or one generated from the method name. With the `CREATE_IF_NOT_FOUND` strategy, Spring Data prefers a declared query if available, and otherwise creates a query from the method name.
3. **`PartTree`** represents the condition structure parsed from the method name, such as the `lastname` property and corresponding comparison operator.
4. **`AbstractQueryCreator`** translates that structure into a query in a model supported by the store. For KeyValue, the query creator builds a `KeyValueQuery`.
5. **`KeyValueOperations`** is the operations contract; `KeyValueTemplate` is the base implementation typically used by repositories.
6. **`QueryEngine`** reads criteria and sort from `KeyValueQuery`, then coordinates execution appropriately with the adapter.
7. **`KeyValueAdapter`** provides operations over the keyspace and underlying data. The concrete adapter decides how data is read and how the query is executed.

The diagram illustrates core roles and relationships, not a guarantee that every store module uses the exact same query creator, query engine, or adapter.

## 3. Roles of PartTree and AbstractQueryCreator

`PartTree` is the syntactic model of a derived query. For example:

```java
List<Person> findByLastnameAndFirstname(String lastname, String firstname);
```

The predicate has two condition parts joined by `And`. `PartTree` preserves that structure so the query creator does not have to re-parse the method name string in an adapter-specific way.

`AbstractQueryCreator` is Spring Data Commons' abstraction for translating parts inside `PartTree` into a concrete query. Spring Data KeyValue provides corresponding query creators, for example:

- `PredicateQueryCreator`: creates a `KeyValueQuery` based on `java.util.function.Predicate`.
- `SpelQueryCreator`: creates a query based on SpEL expressions.

The query creator must produce a criteria type that the query engine understands. A query creator producing `Predicate` requires a query engine that supports predicates; a query creator producing SpEL criteria requires a corresponding engine capable of handling SpEL.

## 4. What Does CachingKeyValuePartTreeQuery Cache?

The official Javadoc describes `CachingKeyValuePartTreeQuery` as an implementation of `KeyValuePartTreeQuery` using a predetermined `AbstractQueryCreator`, capable of caching a query created once. Therefore, the safe understanding is that caching belongs to the **query-creation path** of the repository query, avoiding repeated work to construct a reusable query.

| Subject | Role or Scope | Is It an Entity Result Cache? |
|---|---|---|
| `QueryMethod` | Metadata describing the repository method, passed into the query object | No |
| Query created by query creator | This is the part the Javadoc describes as having a created-query cache | No |
| Returned `List<Person>` result | Produced when the query executes via operations/adapter | No |
| Entities in the keyspace | Data managed by the adapter and store | No |
| Results of all repository methods | No guarantee of a global cache | No |

Distinguish between two scenarios:

```java
List<Person> first = repository.findByLastname("Gierke");
List<Person> second = repository.findByLastname("Strobl");
```

The two calls have different parameters and remain two separate business executions. Do not design an application assuming the second call receives the list from the first call simply because the query implementation name contains `Caching`.

Similarly, if a Person is updated in the store, subsequent query calls still pass through the data execution path. Whether the read observes the change depends on the adapter, transactions, consistency level, and how the application updates the store; `CachingKeyValuePartTreeQuery` is not a mechanism for retaining result snapshots.

## 5. Cache Scope and What the API Does Not Guarantee

Public Javadoc confirms the role of caching the created query, but does not specify a data-cache contract with properties such as:

- A static cache shared across all repositories in the JVM.
- A global cache shared across application contexts.
- An application-configurable cache key.
- TTL, eviction policy, or capacity limits.
- A public API to clear the cache or refresh queries.
- Caching results keyed by each invocation's parameter values.

Therefore, do not rely on those properties in application design unless the documentation for the exact version in use publishes them. Treat this cache as an internal optimization tied to `RepositoryQuery` creation, not a distributed cache or business data cache.

The query object is constructed with metadata from a `QueryMethod`, `KeyValueOperations`, and a query creator. That is the context for knowing which repository method the query is configured for. However, do not extrapolate this into a guarantee that every repository instance or every context shares the same cache object. Internal retention scope and lifecycle management may vary by implementation or version.

## 6. Query Caching Does Not Replace Query Execution

After the query is prepared, `KeyValuePartTreeQuery` executes it via `KeyValueOperations`. For Map repositories, the default configuration uses `PredicateQueryCreator` and the corresponding query engine infrastructure. Map repositories sit atop `KeyValueTemplate`, while `MapKeyValueAdapter` provides access to the Map/keyspace.

That means query caching does not automatically eliminate work such as:

1. Reading data from the keyspace.
2. Evaluating the predicate over entities if the adapter must filter in memory.
3. Applying sorting or result limits if requested by the query.
4. Converting results to the repository's return type.

For instance, `findByLastname("Gierke")` on the Map adapter may still have to scan entries in the keyspace to evaluate the condition, depending on how the query engine and adapter execute. Optimizing query creation does not automatically build an index on `lastname` and does not turn filtering into an ID lookup.

Consequently, if a query remains slow on repeated calls, inspect query cost, keyspace size, comparators, predicates, the adapter, and secondary indexes. Do not assume that leveraging caching in `CachingKeyValuePartTreeQuery` will solve data-read latency.

## 7. Query Creator and Query Engine Configuration Must Be Compatible

For Map repositories, `@EnableMapRepositories` allows configuring `queryCreator` and `queryEngineFactory`. The current API declares `PredicateQueryCreator` as the default query creator. The configured query engine must understand the query type produced by the creator.

Example enabling Map repositories with default configuration:

```java
@Configuration
@EnableMapRepositories(basePackages = "com.example.repositories")
class KeyValueConfiguration {
}
```

When you need to swap the query creator or query engine, configure both components as a compatible pair. A query creator producing `Predicate` cannot be arbitrarily paired with a query engine that only knows how to process SpEL criteria.

`QueryCreatorType` is a metadata annotation allowing a store to specify the query creator and `RepositoryQuery` type to construct. In the current API, `repositoryQueryType` defaults to `KeyValuePartTreeQuery`; `@EnableMapRepositories` declares `PredicateQueryCreator` as the default query creator. `KeyValueRepositoryFactoryBean` also exposes configuration for the query creator and query type. Thus, whether a specific repository method uses `KeyValuePartTreeQuery` or a specialized implementation such as `CachingKeyValuePartTreeQuery` depends on how the repository factory/query lookup is configured in the version and store module in use.

Do not conclude that every application with `@EnableMapRepositories` automatically uses `CachingKeyValuePartTreeQuery`. Check the query type chosen by the actual configuration. This is also why you should distinguish class names in the API from the implementation actually running inside the repository proxy.

## 8. When Is Query Caching Useful?

Query caching helps when the same query definition is invoked repeatedly and query-creation cost is a noticeable share of total cost. It reduces query reconstruction work according to what the implementation supports.

Practical benefit depends on the balance between:

- Time spent parsing/creating the query.
- Time spent executing the query on the adapter.
- Number of entities that must be scanned and filtered.
- Cost of sorting, pagination, and result conversion.

If most of the time goes into scanning the Map or converting entities, optimizing query creation may make only a minor difference. If queries are simple, data is small, and query-creation cost is already low, caching may also yield no easily measurable improvement.

Do not use query caching as a substitute for indexes, keyspace design, predicate optimization, or choosing an adapter suited to your data scale.

## 9. Common Misconceptions

**Confusing query caching with result caching.** `CachingKeyValuePartTreeQuery` is not documented as a cache storing returned `List<Entity>` results. Results are still produced by executing the query.

**Assuming every call to the same method returns stale data.** Passed arguments and store state still affect each execution. Do not infer result behavior solely from the class name.

**Assuming the cache has JVM-wide scope.** Public APIs do not promise a static cache, cross-context sharing, or eviction policies. Avoid depending on scope not confirmed by documentation.

**Assuming the cache automatically builds indexes.** Query caching does not create property indexes and does not change the keyspace structure.

**Assuming every Map repository uses the caching implementation.** The query type is chosen by the repository factory and metadata/configuration. Verify the actual implementation.

**Pairing incompatible query creator and query engine.** The query engine must be able to process the criteria generated by the query creator. Verify the pair configuration when customizing.

**Measuring performance solely by repository creation time.** Measure query invocation, filtering cost, sorting, and result processing against the real adapter as well.

## 10. How to Verify Behavior in an Application

When verifying query caching in the Spring Data KeyValue version in use, you can check step by step:

1. Identify the configured repository factory and query lookup strategy.
2. Identify the actual query creator and `RepositoryQuery` type selected for derived queries.
3. Check whether the query method is parsed into `PartTree` as expected.
4. Call the same method with two different sets of parameters and verify each returns the matching set of entities.
5. Add or update an entity via repository/template and re-run the query to verify the new data is observed according to adapter semantics.
6. Measure query-creation cost and store execution cost separately if performance evaluation is needed.
7. When replacing `queryCreator` or `queryEngineFactory`, verify the query creator emits the exact criteria format the engine can handle.

If results appear stale, first verify whether data was actually written to the same adapter/keyspace and whether the query was invoked again. Do not blame the query-definition cache unless you have proved that execution results themselves are being retained by another caching layer.

## 11. References

- [Javadoc: CachingKeyValuePartTreeQuery](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/query/CachingKeyValuePartTreeQuery.html)
- [Javadoc: KeyValuePartTreeQuery](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/query/KeyValuePartTreeQuery.html)
- [Javadoc: QueryCreatorType](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/config/QueryCreatorType.html)
- [Javadoc: EnableMapRepositories](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data KeyValue: Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
