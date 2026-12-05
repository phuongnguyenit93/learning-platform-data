# Mismatched QueryCreator, QueryEngine, or SortAccessor

When a Repository saves and reads by ID normally, yet derived query methods fail to run, return wrong results, or sort incorrectly, one cause to check is an incompatible configuration of `QueryCreator`, `QueryEngine`, and `SortAccessor`. These three components form a contract: the query creator produces query conditions, the query engine understands and executes those conditions, and the sort accessor converts `Sort` into a representation the query engine can use.

In `SPRING_DATA_KEY_VALUE`, `KeyValueTemplate` and `KeyValueAdapter` provide the query execution path for a keyspace. Repository query methods use `PartTree` parsing to build a `KeyValueQuery`; the query creator and query engine configurations must agree on the criteria type. If an application replaces one component while leaving the others unchanged, errors typically surface only when invoking query methods or using sorting/pagination.

## 1. Three Components with Three Distinct Responsibilities

| Component | Responsibility | Question to Answer |
|---|---|---|
| `QueryCreator` | Converts `PartTree` and method parameters into a `KeyValueQuery` | What criteria type does the generated condition have? |
| `QueryEngine` | Receives the query, extracts criteria/sort/offset/rows, and executes on `KeyValueAdapter` | Does the engine understand the criteria produced by the creator? |
| `SortAccessor` | Reads `Sort` from `KeyValueQuery` and converts it to the sort type required by the engine | Does the comparator or store-specific sort have the right type and semantics? |

The three components can be visualized as follows:

```mermaid
flowchart LR
    A[Repository query method] --> B[PartTree + parameters]
    B --> C[QueryCreator]
    C --> D[KeyValueQuery]
    D --> E[CriteriaAccessor]
    D --> F[SortAccessor]
    E --> G[QueryEngine]
    F --> G
    G --> H[KeyValueAdapter]
    H --> I[Keyspace data]
```

`QueryEngine` is parameterized over three generic types: adapter, criteria, and sort. Its constructor takes a `CriteriaAccessor` and a `SortAccessor`; its execution methods accept criteria, sort, offset, row count to read, and keyspace. Therefore, the criteria type and sort type supplied by the two accessors must match the configured engine.

## 2. Compatibility Contract Between Creator and Engine

A `QueryCreator` can build a syntactically valid query that the engine still cannot execute if it expects a different criteria type.

Spring Data KeyValue has two typical query-creation approaches:

| Query Creator | Generated Condition Form | Corresponding Query Engine |
|---|---|---|
| `PredicateQueryCreator` | `Predicate<?>` | `PredicateQueryEngine` |
| `SpelQueryCreator` | `KeyValueQuery<SpelExpression>` | `SpelQueryEngine`, via a criteria accessor that converts the expression to `SpelCriteria` |

`PredicateQueryEngine` executes criteria of type `Predicate<?>`. `SpelQueryCreator` builds a `KeyValueQuery` containing a `SpelExpression`; `SpelQueryEngine` accepts `SpelCriteria`, comprising the `SpelExpression` and an `EvaluationContext`, via the criteria accessor. Both engines work with `KeyValueAdapter`, but they do not understand the same condition representation.

`CriteriaAccessor.resolve(query)` is responsible for extracting criteria from `KeyValueQuery` and optionally converting them to the type required by the engine. If the criteria are invalid for a specific accessor, the API contract allows throwing `IllegalArgumentException`. This is a helpful clue when a stack trace indicates the failure happened during the criteria resolution step.

Example of an incompatible pair:

```text
PredicateQueryCreator
        |
        v
KeyValueQuery<Predicate<?>>
        |
        v
SpelQueryEngine expects SpelCriteria
```

In this case, the creator generates a predicate, while the engine tries to resolve the criteria as `SpelCriteria`. Depending on the accessor and configuration, the error may appear during criteria validation, casting, or query execution. If the error is not caught early, results can also be wrong because the engine interprets the query under a different representation.

The reverse direction is also invalid:

```text
SpelQueryCreator
        |
        v
KeyValueQuery<SpelExpression>
        |
        v
CriteriaAccessor -> SpelCriteria
        |
        v
PredicateQueryEngine expects Predicate<?>
```

The core rule is that the query engine must be able to handle the query produced by the query creator. The `@EnableMapRepositories` documentation explicitly states this compatibility requirement.

## 3. Compatibility Contract Between Engine and Sort Accessor

`SortAccessor<T>` defines the `resolve(KeyValueQuery<?> query)` method. It reads `query.getSort()` and can convert `Sort` into a representation suitable for the engine. If the query declares no sort, the accessor may return `null`; that is normal.

Two common built-in implementations:

| Sort Accessor | How It Builds Comparator | Characteristics |
|---|---|---|
| `PathSortAccessor` | `PropertyPathComparator` | Accesses properties via Spring Data property paths |
| `SpelSortAccessor` | `SpelPropertyComparator` | Reads properties using Spring Expression Language |

Both can provide a `Comparator<?>`, but their property access semantics differ. Thus, sharing the same generic type does not guarantee equivalent behavior. If the query engine or adapter relies on property paths, using a SpEL-based accessor can cause property access to behave differently than expected; the reverse is also true.

When sorting fails to work, check all three points:

1. Was `Sort` actually attached to the `KeyValueQuery`?
2. Does `SortAccessor` resolve the property properly and produce a suitable comparator?
3. Does `QueryEngine` receive and apply that sort representation in `execute(criteria, sort, offset, rows, keyspace)`?

Do not conclude that sorting was applied simply because the query method contains `OrderBy` or the caller passed a `Sort`. Verify results against the actual adapter.

## 4. Commonly Used Configuration Combinations

For Map repositories, the predicate approach is the default option described in the Spring Data KeyValue documentation for query derivation. A typical combination is:

```text
PredicateQueryCreator
        +
PredicateQueryEngine
        +
PathSortAccessor
```

For the SpEL-based query path, the corresponding combination is:

```text
SpelQueryCreator
        +
SpelQueryEngine
        +
SpelSortAccessor
```

These pairs illustrate the compatibility principle. Real configurations may use custom factories or adapters; verify the defaults of your project's exact Spring Data version. Do not swap a single class following an example from another module without verifying the rest of the chain.

## 5. Configuring Query Creator and Sort Accessor for Map Repositories

`@EnableMapRepositories` provides attributes to configure query derivation:

- `queryCreator`: the `AbstractQueryCreator` class used to build PartTree queries.
- `queryEngineFactory`: the factory providing `QueryEngine`.
- `sortAccessor`: the class converting `Sort` into the representation used by the engine.

Example preserving the predicate approach and property-path sorting:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.repository.query.PredicateQueryCreator;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.customer.repository",
        queryCreator = PredicateQueryCreator.class,
        sortAccessor = PathSortAccessor.class
)
public class MapRepositoryConfiguration {
}
```

This example explicitly specifies the query creator and sort accessor for the predicate approach. `queryEngineFactory` is not overridden here, so the infrastructure uses the appropriate default factory for the Map repository configuration in the running version. If the project has a custom factory or a manually constructed `KeyValueTemplate`/adapter, verify the actual engine used by the adapter.

The `queryCreator` and `queryEngineFactory` attributes on `@EnableMapRepositories` were added in Spring Data KeyValue 3.3.1; `sortAccessor` has existed since 3.1.10. In older versions, these configurations may not exist or may use a different mechanism. Check your actual dependencies before copying configurations.

## 6. Role of `QueryEngineFactory`

`QueryEngineFactory` is the contract that creates a `QueryEngine` via its `create()` method. The factory is used in configuration to supply the engine. When configuring both a query engine and a sort accessor, the infrastructure can pass the selected sort accessor into the factory's constructor according to supported conventions.

A custom factory must ensure:

- It returns the right `QueryEngine` type for the criteria generated by `QueryCreator`.
- It uses a `SortAccessor` compatible with the sort type expected by the engine.
- The engine can execute both `count` and `execute` using the same criteria representation.
- The adapter is registered with the engine according to the active infrastructure/adapter mechanism.
- The factory has a constructor matching how Spring Data instantiates it: a constructor accepting `SortAccessor` when configuration supports passing the accessor, or a no-arg constructor when that mechanism is not used.

Do not create a factory merely to rename a class or wrap an incompatible engine. If you only need the default configuration, keep the module's default factory.

## 7. Distinguishing the Adapter-Held Engine from Repository Configuration

Some adapters extend `AbstractKeyValueAdapter`, which holds a `QueryEngine` to delegate `find` and `count` operations. `MapKeyValueAdapter` also has constructors accepting `QueryEngine` or `SortAccessor`, in addition to constructors using defaults.

This matters when an application creates `KeyValueTemplate` and the adapter manually with `@Bean`: setting `queryCreator` on the Repository configuration alone does not automatically prove that the custom adapter was instantiated with the matching engine. Inspect the actual adapter object and where its engine is attached.

Example initializing a Map adapter with an explicit engine:

```java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

MapKeyValueAdapter adapter = new MapKeyValueAdapter(
        ConcurrentHashMap.class,
        new PredicateQueryEngine(new PathSortAccessor())
);
```

This snippet demonstrates creating a Map adapter with a predicate query engine and a path sort accessor. With this manual initialization, the Repository query creator must still generate matching predicates. Do not configure a creator that emits `SpelCriteria` and attach it to an adapter using `PredicateQueryEngine`.

When using a custom adapter extending `AbstractKeyValueAdapter`, check whether the adapter's constructor takes a `QueryEngine` or `SortAccessor`, and make sure it does not silently use a default engine that differs from the configured query derivation.

## 8. Query Methods and Direct Queries via Template

A query method:

```java
List<Person> findByLastname(String lastname);
```

is parsed by Spring Data into a `PartTree`; `QueryCreator` creates a `KeyValueQuery` from the conditions and parameters. The query engine then executes the query through the adapter.

The application can also construct `KeyValueQuery` directly:

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>(
        "lastname == 'targaryen'"
);
query.setSort(Sort.by(Sort.Direction.DESC, "age"));

Iterable<Person> people = operations.find(query, Person.class);
```

This example represents a SpEL-based query. When using SpEL, the query engine must understand the corresponding SpEL representation and the sort accessor must create comparators with compatible property access. The Template API documentation describes `SpELQueryEngine` as the engine used when no customization is present; verify the engine attached to the adapter in your actual configuration.

If query methods work while direct Template calls fail, the two paths may be generating or sending different criteria types. Identify the actual `KeyValueQuery` type and the engine the adapter uses, rather than inspecting only the Repository method name.

## 9. Symptoms of Incompatible Configuration

| Symptom | Suspected Area | How to Check |
|---|---|---|
| CRUD by ID works, query methods fail | Query creator/engine disagree on criteria type | Check `queryCreator`, `queryEngineFactory`, and the adapter's engine |
| Repository starts up, but queries throw exceptions at runtime | Criteria accessor does not accept the representation produced by creator | Check criteria type in `KeyValueQuery` and engine generic types |
| Query does not throw, but always returns empty list | Engine misinterprets criteria or query is converted incorrectly | Inspect generated conditions, bound parameters, and adapter execution |
| Sort is ignored | Sort was not attached to query or accessor returns null | Check `query.getSort()` and `SortAccessor.resolve()` output |
| Sort throws exception reading property | Accessor is incompatible with property model or property is inaccessible | Check `PathSortAccessor`/`SpelSortAccessor`, getters, and property paths |
| Sort yields different results across two configs | The two accessors access properties differently | Check comparator and null/nested property semantics |
| ApplicationContext fails to create factory | Factory lacks constructor required by infrastructure or config class is wrong | Check constructors, `create()`, and API version |
| `Page` content and total count are inconsistent | Engine's `execute` and `count` handle criteria differently | Check both paths in custom `QueryEngine` |
| Changing adapter alters query behavior | New adapter uses a different engine/accessor | Check constructor and query engine wired inside new adapter |

## 10. Step-by-Step Diagnostic Workflow

When an error occurs, proceed in order to identify the faulty layer:

1. **Confirm the call type:** did the error happen in CRUD, a query method, `KeyValueTemplate.find`, `count`, `exists`, or sorting/pagination? If CRUD by ID still works, focus on the query path.
2. **Confirm versions:** check the actual Spring Data KeyValue and Spring Data Commons versions. Cross-check when `queryCreator`, `queryEngineFactory`, and `sortAccessor` were introduced.
3. **Read Repository configuration:** locate `@EnableMapRepositories`, `@QueryCreatorType` if present, `queryCreator`, `queryEngineFactory`, and `sortAccessor`.
4. **Inspect the actual adapter:** if a custom `KeyValueTemplate` bean exists, check which adapter is injected and where the engine is configured.
5. **Inspect criteria:** determine whether the creator produces predicates, SpEL criteria, or a custom representation.
6. **Inspect the engine:** match the generic criteria type and `CriteriaAccessor` used by the engine.
7. **Inspect sorting:** verify `Sort` is present, the accessor resolves it, and the result type matches the engine.
8. **Inspect property access:** for SpEL, ensure properties have required getters/setters; for path accessors, verify property paths are valid.
9. **Check `count` and `execute`:** custom engines must apply the same criteria semantics for both content queries and counting.
10. **Write an integration test:** invoke both query methods and Template directly through the application's actual adapter/configuration.

Do not try to fix the issue by changing `Sort` everywhere or renaming query methods before knowing where criteria and engine mismatch.

## 11. Testing the QueryCreator/QueryEngine Pair

A minimal integration test should exercise filtering, sorting, counting, and pagination on the same dataset:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

interface PersonRepository extends CrudRepository<Person, String> {
    Page<Person> findByLastname(String lastname, Pageable pageable);
}
```

Integration test example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

@SpringBootTest
class PersonRepositoryQueryIntegrationTest {

    @Autowired
    PersonRepository repository;

    @Test
    void filtersSortsCountsAndPagesUsingConfiguredQueryEngine() {
        repository.deleteAll();
        repository.saveAll(List.of(
                new Person("P-1", "Targaryen", 31),
                new Person("P-2", "Targaryen", 24),
                new Person("P-3", "Stark", 28)
        ));

        Page<Person> page = repository.findByLastname(
                "Targaryen",
                PageRequest.of(0, 1, Sort.by("age").ascending())
        );

        assertThat(page.getContent())
                .extracting(Person::getId)
                .containsExactly("P-2");
        assertThat(page.getTotalElements()).isEqualTo(2);
        assertThat(page.getTotalPages()).isEqualTo(2);
    }
}
```

`Person` is a domain entity with constructor `(String id, String lastname, int age)` and `getId()`. The example assumes the adapter supports paging and the Repository query method takes `Pageable`. For adapters that do not support `Page`, substitute an appropriate `List`/`Sort` test. The test must run against the real active configuration, not just a mocked Repository.

Cases you should add:

- A query with `And` and `Or` conditions to confirm the creator builds the right criteria.
- A nested property to verify how the accessor handles paths.
- No sort and multi-field sort.
- Null values if allowed by the domain.
- `count` results matching the number of elements satisfying the same conditions.
- Direct queries via `KeyValueTemplate` if the application uses that API.
- A context startup test to confirm any custom factory is instantiated properly.

## 12. Testing SortAccessor in Isolation

When sorting has issues, isolate accessor testing from the full Repository:

1. Build a `KeyValueQuery` with an explicit `Sort`.
2. Call `resolve(query)` on the configured accessor.
3. Verify the accessor returns the expected comparator or representation.
4. Apply the comparator to entities with different and equal sort values.
5. Check nested properties, nulls, and supported data types.

`PathSortAccessor` fits when comparators are based on property paths. `SpelSortAccessor` uses SpEL to build comparators; when using SpEL, property access must satisfy the evaluation model's requirements. Do not swap the accessor just because a sort test fails; first verify the property name is accurate and accessible.

## 13. Notes When Upgrading Spring Data

Configuration attributes and query implementations can change across release lines. Several important API milestones:

| API | Version Noted in Javadoc | Significance |
|---|---|---|
| `sortAccessor` on `@EnableMapRepositories` | 3.1.10 | Allows configuring the accessor for sorting |
| `queryCreator` on `@EnableMapRepositories` | 3.3.1 | Allows choosing the creator for PartTree queries |
| `queryEngineFactory` on `@EnableMapRepositories` | 3.3.1 | Allows choosing the factory that creates `QueryEngine` |
| `PredicateQueryEngine` | 3.3 | Engine executing `Predicate`-style criteria |

When upgrading:

- Check the release train and the Spring Data Commons version paired with Spring Data KeyValue.
- Check import packages since classes reside in `org.springframework.data.keyvalue.core` or `org.springframework.data.keyvalue.repository.query`.
- Check constructors of custom `QueryEngineFactory` and custom engines.
- Check the default query creator/engine/sort accessor of the new version rather than assuming old defaults were preserved.
- Re-run integration tests for queries, counts, sorting, and paging after upgrading.
- Do not mix Spring Data JARs from different release trains on the same classpath.

## 14. Checklist for Resolving Configuration Mismatches

- [ ] Determined whether the failure belongs to CRUD or query execution.
- [ ] Verified the actual Spring Data KeyValue version.
- [ ] Identified the `QueryCreator` in use.
- [ ] Identified the actual `QueryEngine` created and attached to the adapter.
- [ ] Criteria type generated by the creator is compatible with the engine/accessor.
- [ ] `SortAccessor` returns the representation expected by the engine.
- [ ] Factory has a constructor and `create()` matching the configuration.
- [ ] Adapter is not silently using a default engine different from the Repository configuration.
- [ ] Property paths/getters/SpEL access are valid.
- [ ] `execute` and `count` produce logically consistent results.
- [ ] Integration tests run against the real `ApplicationContext` and adapter.

## 15. Takeaways

- `QueryCreator` builds `KeyValueQuery`; `QueryEngine` executes criteria; `SortAccessor` converts `Sort` into a representation for the engine.
- Creator and engine must agree on criteria types. `PredicateQueryCreator` pairs with an engine handling `Predicate`; `SpelQueryCreator` builds `KeyValueQuery<SpelExpression>` which a criteria accessor converts into `SpelCriteria` for `SpelQueryEngine`.
- `PredicateQueryEngine` uses `Predicate<?>`; `SpelQueryEngine` uses `SpelCriteria`; both can handle sorting as comparators, but how they construct comparators differs.
- `PathSortAccessor` relies on property paths; `SpelSortAccessor` relies on SpEL. Returning a comparator in both cases does not mean identical semantics.
- `QueryEngineFactory` creates the engine and must be configured consistently with the creator/accessor; custom factories must follow the instantiation conventions of the version in use.
- `AbstractKeyValueAdapter` holds a `QueryEngine` to execute find/count; inspect the real adapter when an application manually defines `KeyValueTemplate` or the adapter.
- CRUD by ID can still work when the query path is broken; check query creator, engine, and sort accessor when only query methods fail.
- Test filtering, sorting, counting, and paging together with integration tests against the real adapter, not just mocked Repositories.

## API References

- [EnableMapRepositories – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [QueryEngine – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/QueryEngine.html)
- [PredicateQueryEngine – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/PredicateQueryEngine.html)
- [SpelQueryEngine – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/SpelQueryEngine.html)
- [SortAccessor – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/SortAccessor.html)
- [Map Repositories – Spring Data KeyValue Reference](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
