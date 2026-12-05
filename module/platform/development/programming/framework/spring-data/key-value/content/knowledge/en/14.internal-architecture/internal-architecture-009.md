# `QueryEngine`, `CriteriaAccessor`, and `SortAccessor` in Query Execution

When an application calls `KeyValueTemplate.find(...)`, `count(...)`, `exists(...)`, or `findInRange(...)`, the query request must be interpreted before the adapter can read data. In the Spring Data KeyValue architecture, `QueryEngine` coordinates query execution; `CriteriaAccessor` and `SortAccessor` provide access to the filter criteria and sorting information from the query object. These components connect the generic query model with how a concrete adapter reads and processes values.

Understanding their boundaries of responsibility helps trace query execution flows, identify where to extend when the default query engine does not meet requirements, and avoid confusing filter criteria, result ordering, entity metadata, and physical store operations.

## 1. Overall Picture of a Query

A query through `KeyValueTemplate` typically passes through the following components:

1. **Query caller API**: a service or repository requests find, count, existence check, or a result range.
2. **Query object**: holds filter conditions, sort details, and any required query limits.
3. **Mapping metadata**: identifies the entity type, keyspace, ID, and data conversion rules.
4. **QueryEngine**: coordinates interpreting the query and executing it for the requested entity type.
5. **CriteriaAccessor**: provides the filter criteria from the query for the engine to process.
6. **SortAccessor**: provides sorting information for the engine to apply if the query requests sorting.
7. **KeyValueAdapter**: accesses actual data in the backend's keyspace.
8. **Mapping/conversion**: converts results into the entity expected by the application.

```mermaid
flowchart TD
    A["Service or Repository"] --> B["KeyValueTemplate"]
    B --> C["Query object"]
    B --> D["Mapping metadata: entity / keyspace"]
    C --> E["QueryEngine"]
    D --> E
    E --> F["CriteriaAccessor"]
    E --> G["SortAccessor"]
    E --> H["KeyValueAdapter"]
    F --> H
    G --> H
    H --> I["Values in keyspace"]
    I --> J["Mapping / conversion"]
    J --> K["Entity results"]
```

The diagram shows logical roles. Call details between classes and whether an engine performs certain steps directly or through helpers depend on the Spring Data KeyValue version and concrete implementation.

## 2. What Information Does the Query Object Carry?

A query object represents a data read request in a structure that templates and query engines can process. With KeyValue, `KeyValueQuery` can be constructed from `Criteria`:

```java
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<Criteria> query = new KeyValueQuery<>(
    Criteria.where("status").is("ACTIVE")
        .and("age").greaterThan(18)
);
```

This query expresses the logical condition equivalent to:

```text
status = "ACTIVE" AND age > 18
```

The query object can also carry sorting or limit/range details depending on the API and how the query is constructed. The query object describes *what to find*; it does not read the Map directly, does not resolve the physical backend itself, and does not already hold the resulting entity list.

## 3. `QueryEngine` Coordinates Execution

`QueryEngine` is the central component interpreting a query and coordinating the steps needed to return results. The engine's responsibilities can be understood through these tasks:

- Receiving the query along with the entity type requested by the caller.
- Extracting condition details from the query via the Criteria access mechanism.
- Extracting sort details when the query requests sorting.
- Coordinating with the adapter to read data in the corresponding keyspace.
- Applying conditions and query limits according to engine/adapter capabilities.
- Returning results in the shape required by the invoked operation.

The engine does not replace `KeyValueAdapter`. The adapter is responsible for communicating with the storage structure; the engine is responsible for understanding and executing the meaning of the query over that data. Separating these two duties allows the same query abstraction to be used with different adapters, provided the adapter and engine satisfy a compatible contract.

The processing flow can be visualized conceptually:

```text
execute(query, entityType, operation):
    metadata  = mappingContext.getEntity(entityType)
    keyspace  = resolveKeyspace(metadata)
    criteria  = criteriaAccessor.getCriteria(query)
    sort      = sortAccessor.getSort(query)
    values    = adapter.readValues(keyspace)
    matches   = evaluate(criteria, values)
    ordered   = applySort(sort, matches)
    return applyOperation(operation, ordered)
```

This is pseudocode illustrating responsibilities, not a Java API signature to copy into an application. Depending on the adapter, the engine may push down part of the criteria, sorting, or limits to the backend rather than reading all values and processing them in memory.

## 4. `CriteriaAccessor`: Accessing Filter Conditions

`CriteriaAccessor` focuses on the condition part of a query. The query engine needs to know which property the caller wants to filter on, which operator, and what comparison value. The accessor helps the engine extract or interpret the Criteria part according to the query model's contract.

Example:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE")
    .and("age").greaterThan(18);

KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);
```

Conditions can include:

- Equality comparisons, such as `is("ACTIVE")`.
- Greater-than or less-than comparisons if supported by the query engine.
- Multiple conditions combined via `and` or `or`.
- Conditions across multiple entity properties.

The accessor does not itself guarantee every Criteria operator works across every adapter. Final capabilities depend on the query engine evaluating the expression and the adapter supplying data in a way the engine can evaluate.

### Property Path and Metadata

Property names in Criteria must match the entity model:

```java
Criteria.where("status").is("ACTIVE");
```

`status` is an entity property, not a keyspace, ID, or SQL column name. For nested properties, collections, or special data types, path resolution depends on mapping and query engine capabilities. Do not assume all adapters support nested properties identically.

## 5. `SortAccessor`: Accessing Sorting Requirements

`SortAccessor` is responsible for providing sort details attached to a query so the engine knows which properties and directions results should be ordered by.

Example of sorting intent:

```java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("lastName"),
    Sort.Order.asc("id")
);
```

This Sort requests ascending order by `lastName`, then by `id`. Adding a unique secondary criterion such as ID makes ordering more deterministic when multiple entities share the same last name.

In the query architecture, `SortAccessor` separates reading the sort request from concrete execution. The query engine can translate sort details into a comparator or an equivalent structure supported by the adapter. With a backend that has native sorting, the implementation can push the request down to the backend; with an in-memory adapter, the engine can sort results after reading.

Do not treat the presence of `Sort` in a query as proof that the adapter executed sorting at the storage layer. Check the capabilities and contract of the specific engine/adapter.

## 6. Criteria and Sort Are Independent Concerns

Criteria determines which entities are retained; Sort determines the order of those entities. Both requirements can appear in the same query, yet neither replaces the other.

| Component | Answers Question | Example |
|---|---|---|
| Criteria | Which entities match? | `status = ACTIVE` |
| Sort | In what order are results arranged? | `lastName ASC, id ASC` |
| Range/limit | Which slice of results to take? | `offset = 20`, `rows = 10` |
| Entity type | What kind of object to read? | `Person.class` |
| Keyspace metadata | Which logical region to read? | `people` |

The logical order is usually to determine the matching result set, apply required ordering, and then apply range limits if requested by the API. Whether the adapter can optimize or push steps down to the backend depends on the implementation.

## 7. QueryEngine Serves Multiple Operations

Different template APIs can rely on the same query model:

```java
Iterable<Person> found = template.find(query, Person.class);

long count = template.count(query, Person.class);

boolean exists = template.exists(query, Person.class);

Iterable<Person> range = template.findInRange(
    query,
    Person.class,
    20,
    10
);
```

These operations share the query semantics and entity type, while returning different results:

- `find` returns matching entities.
- `count` returns the number of matching entities.
- `exists` answers whether at least one entity matches.
- `findInRange` returns a slice of results according to the requested offset and row count.

Sharing the query model allows filter criteria to be expressed consistently. However, if data changes between calls, separate `find`, `count`, and `exists` calls may reflect different points in time.

## 8. Role of KeyValueAdapter

The adapter is the boundary between the query engine and the key-value backend. Store, read, update, delete, and keyspace/ID access operations go through the adapter. An adapter may hold values in a JVM Map or connect to another store type.

Example of a nested Map structure:

```text
Outer Map
  "people" -> Inner Map
                "p-101" -> Person(...)
                "p-102" -> Person(...)
  "orders" -> Inner Map
                "o-201" -> Order(...)
```

When a query targets `Person.class`, mapping metadata resolves the `people` keyspace; the adapter supplies data belonging to that region. The query engine and accessors process criteria and sorting over the dataset provided by the adapter.

The Map adapter clearly illustrates the execution flow, but comes with limitations:

- Querying by property may have to scan many values without an index.
- In-memory sorting consumes CPU and may require extra memory for the result set.
- Large offsets can increase the work needed to skip entries before the requested slice.
- Data in a JVM Map is normally lost when the process stops or restarts.
- Multiple instances have separate stores unless another sharing mechanism is configured.

QueryEngine cannot fabricate indexes, transactions, or durability that the adapter/backend does not provide.

## 9. When Should You Change QueryEngine or Accessors?

If the general query model cannot express or execute a backend-specific requirement, you may need an extension at the right point. Before doing so, identify which part is actually missing:

- **Missing condition expression:** inspect the query model, Criteria, or how the accessor supplies conditions.
- **Missing condition interpretation:** inspect the corresponding query engine/query creator.
- **Missing sorting capability:** inspect SortAccessor and the adapter's sorting support.
- **Missing storage operation:** inspect the `KeyValueAdapter` contract or custom adapter.
- **Missing data-type mapping:** inspect the mapping context and converters.

Do not replace the entire query engine if you only need to add support for reading one type of condition. Conversely, changing an accessor is not enough if the backend lacks the required operation or the query engine does not know how to use that information.

Specific extension points can differ across Spring Data KeyValue versions. Verify the API of the version your project uses before implementing a custom solution; do not copy signatures from another version without checking.

## 10. Sequence for Analyzing Query Errors

When a query returns wrong results or fails to execute, trace along the responsibility boundaries:

1. **Check the input query:** are conditions, property paths, operators, and sort as intended?
2. **Check the entity type:** did the template receive the right `Person.class` or target type?
3. **Check mapping metadata:** are keyspace and property metadata resolved as expected?
4. **Check CriteriaAccessor:** did the engine obtain the intended conditions from the query?
5. **Check SortAccessor:** were sort requirements extracted and translated with the right direction/property?
6. **Check QueryEngine:** are criteria, sort, range, and find/count/exists coordinated properly?
7. **Check the adapter:** does the data reside in the expected keyspace and does the adapter return the right values?
8. **Check conversion:** are results mapped back to the right entity type with required fields preserved?

Breaking debugging into these steps isolates faults. For example, a query finding no data could be caused by a wrong property or keyspace rather than missing data in the adapter. Incorrectly ordered results could mean sorting is unsupported or not applied at the right layer.

## 11. Testing Each Responsibility Separately

Tests should span multiple levels to avoid verifying only a final outcome without knowing which component is responsible:

| Test Level | What to Verify |
|---|---|
| Query construction | Criteria and Sort represent the requirement accurately |
| Accessor | Engine extracts the right criteria and sort from the query |
| Query engine | Criteria, ordering, and range are coordinated properly |
| Adapter | Data in the right keyspace is read and returned |
| Mapping | Results have the expected entity type and properties |
| Integration | Calls from `KeyValueTemplate` yield right results on the real adapter |

Example template-level integration test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

@SpringBootTest
class PersonQueryEngineIntegrationTest {

    @Autowired
    KeyValueTemplate template;

    @Test
    void appliesCriteriaAndReturnsMatchingPeople() {
        template.insert(new Person("p-101", "An", "ACTIVE", 25));
        template.insert(new Person("p-102", "Binh", "INACTIVE", 30));

        KeyValueQuery<Criteria> query = new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );

        List<Person> result = new ArrayList<>();
        template.find(query, Person.class).forEach(result::add);

        assertThat(result).extracting(Person::getId).contains("p-101");
        assertThat(result).extracting(Person::getId).doesNotContain("p-102");
    }
}
```

This illustrative example requires a Spring test context with `KeyValueTemplate`, an adapter, and the corresponding entity. If tests share a Map store, clean up data or use distinct IDs. To test sorting, create entities with tied sort values and verify the tie-breaker criterion as well if supported by the adapter.

## 12. Common Misconceptions

**Assuming CriteriaAccessor accesses the database directly.** The accessor's role is to provide/interpret the condition portion from the query model; the adapter is the store access boundary.

**Assuming SortAccessor sorts data itself.** The accessor supplies sort metadata; the query engine or corresponding backend performs the sorting.

**Assuming QueryEngine is the adapter.** The engine coordinates query execution; the adapter interacts with the key-value backend.

**Assuming every query is pushed down to the backend.** Some engines/adapters evaluate conditions or sorting in memory.

**Assuming Sort is always deterministic.** If sort criteria do not distinguish entities with equal values, their relative order may be undefined. Add a unique secondary criterion when needed.

**Assuming swapping an accessor adds arbitrary features.** An accessor cannot invent storage capabilities, indexes, or operators that the engine/adapter does not support.

**Using internal APIs without pinning versions.** Extension points can change between Spring Data versions; verify signatures and contracts for your actual version.

## 13. Checklist for Reading Query Architecture

- The query object holds the right Criteria and Sort as required.
- The entity type is passed accurately.
- Mapping metadata resolves the right keyspace and properties.
- CriteriaAccessor supplies the right criteria to the engine.
- SortAccessor supplies the right ordering and direction.
- QueryEngine coordinates criteria, sort, range, and the target operation.
- The adapter reads data from the right keyspace and honors the storage contract.
- Mapping/conversion returns the expected entity type.
- Tested against the target adapter, not merely assumed from generic APIs.
- Limits regarding indexes, sorting, offsets, concurrency, and durability have been evaluated.

`QueryEngine`, `CriteriaAccessor`, and `SortAccessor` establish key responsibility boundaries in turning a query model into a data read operation. When filtering, sorting, execution coordination, mapping, and adapter access are clearly separated, you can pinpoint which layer handles each part of a query and pick the right extension point when needed.
