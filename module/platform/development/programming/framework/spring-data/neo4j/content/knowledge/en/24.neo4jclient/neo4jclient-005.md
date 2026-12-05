# `fetchAs` and `mappedBy` for DTOs or Custom Results

`Neo4jClient` lets you execute custom Cypher and decide how each result row is converted into the Java type your application needs. When a query returns a DTO, a Java record, aggregated data, or a structure that does not correspond to a `@Node` entity, the `fetchAs(...).mappedBy(...)` API pair is a key extension point.

`fetchAs(Target.class)` declares the desired result type for each row. `mappedBy(...)` accepts a mapping function to convert a Neo4j Java Driver `Record` into an object of that type. The mapping function receives both `TypeSystem` and `Record`, so it can read scalars, lists, nodes, or relationships according to the data types supplied by the driver.

If map-shaped results are enough, you can use `fetch()` without writing a mapper. If the query returns node entities already managed by SDN, you can reuse the mapping function from `Neo4jMappingContext`. Choosing the right approach cleanly separates the query, the returned data structure, and object construction responsibilities.

## 1. Neo4jClient Processing Flow

A read query with `Neo4jClient` typically goes through these steps:

1. Declare the Cypher statement with `query(...)`.
2. Bind values to placeholders like `$personId` using `bind(...).to(...)` or `bindAll(...)`.
3. Choose how to read results using `fetch()`, or choose a target type using `fetchAs(Target.class)`.
4. With `fetchAs`, define `mappedBy(...)` to map each `Record` into an object.
5. Terminate with `one()`, `first()`, or `all()` depending on the expected result count.

```mermaid
flowchart TD
    A[query Cypher] --> B[bind parameters]
    B --> C{Choose read mode}
    C -->|fetch| D[Map String Object]
    C -->|fetchAs Target| E[mappedBy TypeSystem Record]
    E --> F[DTO or custom object]
    D --> G[one / first / all]
    F --> G
```

`Neo4jClient` is a thin utility layer over the Neo4j Java Driver and integrates with Spring's transaction management. This article uses the imperative `Neo4jClient`; `ReactiveNeo4jClient` has a similar vocabulary but returns publishers and has separate API types.

## 2. When to Use `fetch()` vs. `fetchAs()`?

| Read mode | Result type | When to use |
| --- | --- | --- |
| `fetch()` | `Map<String, Object>` per row | Need to quickly read aliases and handle maps in the caller |
| `fetchAs(Dto.class).mappedBy(...)` | DTO or custom object | Want a strongly typed, immutable, easily testable Java type |
| `fetchAs(Entity.class).mappedBy(...)` with custom mapper | Application-constructed entity | Need complete control over entity instantiation |
| `fetchAs(Dto.class).mappedBy(...)` combined with SDN mapping function | DTO containing child entities mapped by SDN | Query returns nodes with mapping metadata and needs to reuse entity rules |

`fetchAs` does not automatically infer DTO constructors from aliases alone. With custom mapping, the `mappedBy` function itself is responsible for creating the object for each record. This differs from some repository DTO projection mechanisms where Spring Data can instantiate objects automatically from constructor or property metadata.

For example, if a map is sufficient, there is no need to create a DTO:

```java
import java.util.Collection;
import java.util.Map;

Collection<Map<String, Object>> rows = neo4jClient.query("""
        MATCH (p:Person)
        RETURN p.personId AS personId, p.name AS name
        ORDER BY name
        """)
    .fetch()
    .all();

String firstName = (String) rows.iterator().next().get("name");
```

Keys in each map are the column names or aliases returned by Cypher. Because maps do not provide compile-time types per field, you must cast or check types when reading values.

## 3. Basic Example: Mapping a Record to a Java Record

Suppose an API needs a compact summary for a user: ID, name, and order count. Cypher returns aliased scalars:

```cypher
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[:PLACED]->(o:Order)
RETURN p.personId AS personId,
       p.name AS name,
       count(o) AS orderCount
```

The DTO can be a Java record:

```java
public record PersonSummary(
    String personId,
    String name,
    long orderCount
) {}
```

Mapping with `fetchAs` and `mappedBy`:

```java
import java.util.Optional;

import org.neo4j.driver.Record;
import org.neo4j.driver.types.TypeSystem;
import org.springframework.data.neo4j.core.Neo4jClient;

public class PersonReadService {

    private final Neo4jClient neo4jClient;

    public PersonReadService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<PersonSummary> findSummary(String personId) {
        return neo4jClient.query("""
                MATCH (p:Person {personId: $personId})
                OPTIONAL MATCH (p)-[:PLACED]->(o:Order)
                RETURN p.personId AS personId,
                       p.name AS name,
                       count(o) AS orderCount
                """)
            .bind(personId).to("personId")
            .fetchAs(PersonSummary.class)
            .mappedBy((TypeSystem typeSystem, Record record) ->
                new PersonSummary(
                    record.get("personId").asString(),
                    record.get("name").asString(),
                    record.get("orderCount").asLong()
                )
            )
            .one();
    }
}
```

In this example:

- `fetchAs(PersonSummary.class)` declares the object type produced for each row.
- `mappedBy` receives a `TypeSystem` and a driver `Record`.
- `record.get("personId")` reads the column aliased `personId`.
- `asString()` and `asLong()` convert `Value` instances into the corresponding Java types.
- `new PersonSummary(...)` constructs the DTO for the current row.

Names passed to `record.get(...)` must match the aliases in the `RETURN` clause. If the query changes `AS personId` to `AS id` while the mapper still reads `personId`, mapping will fail because the record lacks that key.

`TypeSystem` is not required in every mapper. The example above accepts it to show the exact callback signature; when reading only scalars with `asString()`, `asLong()`, etc., you can use a lambda with compiler-inferred parameter types.

## 4. Mapping Multiple Records into a Collection

If the query returns multiple people, use `all()`:

```java
import java.util.List;

public List<PersonSummary> findSummaries(String status) {
    return neo4jClient.query("""
            MATCH (p:Person {status: $status})
            OPTIONAL MATCH (p)-[:PLACED]->(o:Order)
            RETURN p.personId AS personId,
                   p.name AS name,
                   count(o) AS orderCount
            ORDER BY name, personId
            """)
        .bind(status).to("status")
        .fetchAs(PersonSummary.class)
        .mappedBy((typeSystem, record) -> new PersonSummary(
            record.get("personId").asString(),
            record.get("name").asString(),
            record.get("orderCount").asLong()
        ))
        .all()
        .stream()
        .toList();
}
```

Each `Record` produces one `PersonSummary`; `all()` gathers the objects into a collection. In the imperative client, `all()` returns a collection synchronously. If results can be very large, consider limiting in Cypher, paginating, or using the reactive client to stream data as needed.

## 5. Mapping Nested Data with `collect`

One advantage of custom mapping is aggregating related data into a DTO without constructing a full entity graph. For example, returning a director and a list of movie titles:

```cypher
MATCH (p:Person {personId: $personId})-[:DIRECTED]->(m:Movie)
RETURN p.name AS directorName,
       collect(m.title) AS movieTitles
```

DTO:

```java
import java.util.List;

public record DirectorSummary(
    String directorName,
    List<String> movieTitles
) {}
```

Mapper reading a collection from one column:

```java
public Optional<DirectorSummary> findDirectorSummary(String personId) {
    return neo4jClient.query("""
            MATCH (p:Person {personId: $personId})-[:DIRECTED]->(m:Movie)
            RETURN p.name AS directorName,
                   collect(m.title) AS movieTitles
            """)
        .bind(personId).to("personId")
        .fetchAs(DirectorSummary.class)
        .mappedBy((typeSystem, record) -> {
            List<String> titles = record.get("movieTitles")
                .asList(value -> value.asString());

            return new DirectorSummary(
                record.get("directorName").asString(),
                titles
            );
        })
        .one();
}
```

Here, `collect(m.title)` builds a list within a single record. The mapper uses `Value.asList(...)` to convert each element to a `String`. If you want a list of child DTOs, return map projections or nodes in Cypher and read each `Value` according to its structure.

Example returning a map for each movie:

```cypher
MATCH (p:Person {personId: $personId})-[:DIRECTED]->(m:Movie)
RETURN p.name AS directorName,
       collect({title: m.title, released: m.released}) AS movies
```

The mapper can read each map element:

```java
public record MovieItem(String title, int released) {}

List<MovieItem> movies = record.get("movies").asList(value ->
    new MovieItem(
        value.get("title").asString(),
        value.get("released").asInt()
    )
);
```

Key names inside the map (`title`, `released`) are also part of the contract between Cypher and the mapper; changing one side requires updating the other.

## 6. Handling Nulls and Data Types

Neo4j does not store properties with `null` values. When a property does not exist yet is returned under an alias, the `Record` still contains that key and its `Value` represents null. Check before calling conversion methods:

```java
String email = record.get("email").isNull()
    ? null
    : record.get("email").asString();
```

Or map directly to `Optional`:

```java
Optional<String> email = record.get("email").isNull()
    ? Optional.empty()
    : Optional.of(record.get("email").asString());
```

If the query does not return an `email` alias at all, `record.get("email")` will not find the key; that differs from an alias whose value is null. Therefore, always keep columns needed by the mapper in the `RETURN` clause, even when values may be null.

Common conversions:

| Data type in Neo4j | How to read from `Value` |
| --- | --- |
| String | `asString()` |
| Boolean | `asBoolean()` |
| Integer | `asInt()` or `asLong()` |
| Float | `asDouble()` |
| Date | `asLocalDate()` |
| LocalTime | `asLocalTime()` |
| LocalDateTime | `asLocalDateTime()` |
| DateTime | `asZonedDateTime()` |
| List | `asList(...)` |
| Map | `asMap(...)` |

Choose a Java type suited to the value domain. For example, counters or numeric IDs can exceed `int` range, so `long` is often safer. For zoned timestamps, do not convert to a zoneless type if the business logic needs timezone information.

## 7. Using `TypeSystem` in a Mapper

`mappedBy` accepts a `BiFunction<TypeSystem, Record, T>`. `TypeSystem` is the type metadata used by the Neo4j Java Driver when reading results. For simple scalars, you can call `asString()`, `asLong()`, or `asLocalDate()` directly on `Value`. When complex conversions or SDN mapping functions are needed, `TypeSystem` is a required input.

Do not treat `TypeSystem` as Java entity metadata. It describes the driver/Neo4j type system; SDN's domain metadata lives in `Neo4jMappingContext`. The two objects address two different layers of responsibility.

## 8. Reusing SDN Mapping Metadata for Node Entities

Sometimes a custom DTO contains an entity already annotated with `@Node`. There is no need to rewrite all logic that turns a `Node` into an entity when SDN already holds mapping metadata for that class. You can obtain the mapping function from `Neo4jMappingContext`:

```java
import java.util.List;
import java.util.function.BiFunction;

import org.neo4j.driver.types.MapAccessor;
import org.neo4j.driver.types.TypeSystem;
import org.springframework.data.neo4j.core.mapping.Neo4jMappingContext;
```

Domain example:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    private String movieId;

    private String title;
}
```

DTO containing a director's name and a list of movie entities:

```java
public record DirectorWithMovies(String name, List<Movie> movies) {}
```

Service using the mapping function built by SDN:

```java
public class DirectorQueryService {

    private final Neo4jClient neo4jClient;
    private final Neo4jMappingContext mappingContext;

    public DirectorQueryService(
        Neo4jClient neo4jClient,
        Neo4jMappingContext mappingContext
    ) {
        this.neo4jClient = neo4jClient;
        this.mappingContext = mappingContext;
    }

    public Optional<DirectorWithMovies> findByName(String name) {
        BiFunction<TypeSystem, MapAccessor, Movie> movieMapper =
            mappingContext.getRequiredMappingFunctionFor(Movie.class);

        return neo4jClient.query("""
                MATCH (p:Person {name: $name})-[:DIRECTED]->(m:Movie)
                RETURN p.name AS directorName, collect(m) AS movies
                """)
            .bind(name).to("name")
            .fetchAs(DirectorWithMovies.class)
            .mappedBy((typeSystem, record) -> {
                List<Movie> movies = record.get("movies")
                    .asList(value -> movieMapper.apply(typeSystem, value));

                return new DirectorWithMovies(
                    record.get("directorName").asString(),
                    movies
                );
            })
            .one();
    }
}
```

SDN's mapping function takes `TypeSystem` and `MapAccessor`, then applies `Movie`'s mapping metadata to each node element in the list. This is useful when a query returns graph objects that already have entity mapping, while the overall result remains a custom DTO.

Reuse the mapping function only when the input value has a structure compatible with the entity metadata. If a query returns only scalars or aggregated maps, map them manually by alias rather than forcing them into entities.

## 9. Distinguishing `one()`, `first()`, `all()`, and `run()`

After `mappedBy`, choose `one()`, `first()`, or `all()` based on cardinality and intent. `run()` is a separate branch: call it directly after `query(...)` and parameter binding when no records need to be read.

| Terminal call | Meaning | Imperative client |
| --- | --- | --- |
| `one()` | Returns a single result; throws an exception if more than one record is returned | `Optional<T>` |
| `first()` | Retrieves the first row if present | `Optional<T>` |
| `all()` | Retrieves all rows | `Collection<T>` |
| `run()` | Executes the query and returns only a summary, without mapping records | `ResultSummary` |

`one()` fits lookups by ID or unique key. If there are no records, the imperative client returns `Optional.empty()`; if there is more than one record, the method throws an exception. Ensure the Cypher query truly returns at most one row; if the query traverses multi-branch relationships, you may need `DISTINCT`, `collect`, or aggregation to produce a single record.

`first()` retrieves the first row, but if the query lacks `ORDER BY`, "first" is not a guaranteed business order. Use `ORDER BY` when which record comes first matters.

`run()` does not follow `mappedBy`, because it does not map records. Call `client.query(...).bind(...).to(...).run()` for write statements or queries that do not need returned data, such as `CREATE`, `SET`, or `DELETE`. The result is `ResultSummary`; if you need counts of created, modified, or deleted nodes/relationships, read the counters from the summary.

## 10. Imperative and Reactive Mapping

`Neo4jClient` and `ReactiveNeo4jClient` have similar fluent APIs but different API types. With the imperative client:

```java
Optional<PersonSummary> result = neo4jClient.query("""
        MATCH (p:Person {personId: $id})
        RETURN p.personId AS personId, p.name AS name, 0 AS orderCount
        """)
    .bind(id).to("id")
    .fetchAs(PersonSummary.class)
    .mappedBy((typeSystem, record) -> new PersonSummary(
        record.get("personId").asString(),
        record.get("name").asString(),
        record.get("orderCount").asLong()
    ))
    .one();
```

With the reactive client, the mapper is similar, except `one()` returns `Mono<T>` and `all()` returns `Flux<T>`:

In the example below, `reactiveNeo4jClient` is injected by Spring and `id` is a service method parameter.

```java
Mono<PersonSummary> result = reactiveNeo4jClient.query("""
        MATCH (p:Person {personId: $id})
        RETURN p.personId AS personId, p.name AS name, 0 AS orderCount
        """)
    .bind(id).to("id")
    .fetchAs(PersonSummary.class)
    .mappedBy((typeSystem, record) -> new PersonSummary(
        record.get("personId").asString(),
        record.get("name").asString(),
        record.get("orderCount").asLong()
    ))
    .one();
```

A reactive query executes only when the publisher is subscribed to. Do not call blocking APIs inside `mappedBy` in a reactive flow; the mapper should be a fast, synchronous, side-effect-free transformation. Do not subscribe multiple times to the same publisher created from a query.

## 11. Transactions and Mapper Responsibility

`Neo4jClient` integrates with Spring transaction management. When using transactions, ensure the client uses the same `Driver` configured for `Neo4jTransactionManager` or `ReactiveNeo4jTransactionManager`; if you create a separate driver manually, the client cannot synchronize transactions with that manager.

The mapper runs per record and should focus strictly on data conversion. Avoid calling repositories or `Neo4jClient` again inside `mappedBy` to fetch extra data per row. Doing so easily creates N+1 queries, increases latency, and makes transactions hard to reason about. If related data is needed, include the patterns, aggregations, or `collect` in the initial Cypher query.

If a mapper can throw exceptions due to missing aliases, nulls, or type mismatches, the failure will break result reading. Check for nulls, keep aliases stable, and write integration tests covering missing-data branches.

## 12. Common Mistakes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `record.get("name")` cannot find key | Cypher does not return alias `name` or the alias changed | Keep `RETURN ... AS name` aligned with the mapper |
| Calling `asString()` fails | Value is null or a Neo4j type other than string | Check `isNull()` and use the right type conversion |
| `one()` reports multiple results | Query returns multiple records even though one was expected | Fix conditions, use `DISTINCT`, or aggregate per business logic |
| DTO missing fields | `RETURN` omits needed columns or mapper does not read them | Verify result shape and DTO constructor |
| Child entity is not mapped properly | Reading node manually without SDN metadata or input is not a suitable `MapAccessor` | Use the mapping function from `Neo4jMappingContext` when data is a node entity |
| Query executed multiple times | Calling client inside mapper or subscribing repeatedly | Keep mapper pure and structure the query to run once |
| Reactive code returns no results | Publisher has not been subscribed to | Connect the publisher to the application's reactive pipeline |

## 13. Custom Mapping Design Checklist

1. Define stable aliases for every column the mapper needs to read.
2. Choose `fetch()` when maps suffice; choose `fetchAs()` when a DTO or explicit type is needed.
3. Use `mappedBy()` to convert each record into exactly one object.
4. Use `Value` methods matching the data types and check for nulls before converting.
5. Use `collect` or map projections in Cypher to build nested structures instead of querying row by row.
6. Reuse `Neo4jMappingContext` when mapping nodes that already have entity metadata.
7. Choose `one()`, `first()`, `all()`, or `run()` based on cardinality and intent.
8. With the reactive client, keep mappers non-blocking and subscribe exactly once.
9. Ensure the client shares the same driver as the transaction manager when transaction synchronization is needed.
10. Test cases with missing properties, nulls, multiple rows, and type mismatches.

## Conclusion

`fetchAs(Target.class)` specifies the desired result type, while `mappedBy((TypeSystem, Record) -> T)` converts each Neo4j row into a Java object. Use aliases in Cypher as the contract with the mapper; read values via `Record` and `Value`, check for nulls, and convert types explicitly. For DTOs containing node entities managed by SDN, you can reuse the mapping function from `Neo4jMappingContext`. Terminate with `one()`, `first()`, `all()`, or `run()` according to cardinality. Keep mappers pure, avoid nested queries, and respect transaction boundaries so custom result mapping stays clear and efficient.

## References

- [Spring Data Neo4j 8.2.0 — Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Spring Data Neo4j 8.1.2 API — Neo4jClient.MappingSpec](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jClient.MappingSpec.html)
- [Spring Data Neo4j 8.1.2 FAQ — Transactions and Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/faq.html)