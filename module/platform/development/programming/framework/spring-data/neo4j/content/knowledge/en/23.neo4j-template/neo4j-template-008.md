# Deciding Between Template and Client for Results Outside the Domain Model

Spring Data Neo4j (SDN) provides two commonly used APIs when you need to run custom Cypher: `Neo4jTemplate` and `Neo4jClient`. Both execute parameterized queries and can participate in Spring-managed transactions, but they serve two different result shapes.

`Neo4jTemplate` is suitable when the result is an entity belonging to the domain model and you need SDN to map nodes, properties, and relationships according to entity metadata. `Neo4jClient` is suitable when the result has a custom shape for a specific use case: scalars, DTOs, projections, aggregated data, or columns returned via aliases. For those results, the application explicitly maps each record to the desired Java type.

The decision should be based on **result shape and mapping responsibility**, not merely on whether the query is simple or complex.

## 1. Two APIs and two mapping responsibilities

Suppose the graph has `Movie`, `Actor`, and `Review` nodes connected by `ACTED_IN` and `REVIEWED` relationships. A movie detail screen needs to load the `Movie` entity to apply domain rules. A reporting screen, on the other hand, needs the title, review count, and average score. Both use cases may query the graph yet do not need the same result type.

```mermaid
flowchart TD
    Q["Cypher query + parameters"]
    Q --> T["Neo4jTemplate"]
    Q --> C["Neo4jClient"]
    T --> TM["SDN mapping context"]
    TM --> E["Movie entity / entity graph"]
    C --> R["Driver Record + Value"]
    R --> M["Custom mapper"]
    M --> D["DTO / scalar / aggregate"]
```

| Criterion | `Neo4jTemplate` | `Neo4jClient` |
|---|---|---|
| Primary goal | Work with SDN-managed entities | Execute Cypher and read results flexibly |
| Mapping | Based on SDN entity metadata, conversions, and mapping | Application defines how to read each record |
| Suitable results | `Movie`, `Actor`, entity graphs | DTOs, scalars, aggregates, maps, custom projections |
| Relationships | Mapped per entity model and query-returned data | Read the necessary columns, nodes, or relationships manually |
| Control level | High at entity/domain mapping level | High at record and individual result-column level |
| Mapping code | Usually less code when returning entities | Requires explicit mappers, in exchange for result-shape control |

`Neo4jTemplate` is built on SDN's data access infrastructure. `Neo4jClient` is an abstraction closer to the Neo4j Java Driver, providing parameter binding and result mapping without forcing the result to be a domain entity.

## 2. When the result is an entity: choose Neo4jTemplate

When a query returns a `Movie` node and the application wants a `Movie` object, `Neo4jTemplate` is the natural choice:

```java
public Optional<Movie> findMovie(String movieId) {
    return neo4jTemplate.findOne(
            """
            MATCH (m:Movie {id: $id})
            RETURN m
            """,
            Map.of("id", movieId),
            Movie.class);
}
```

The template takes the Cypher query, parameter map, and `Movie` domain type. SDN uses the entity's metadata to map the result, including IDs, properties, and configured conversions.

When multiple entities of the same type are needed:

```java
public List<Movie> findPublishedMovies() {
    return neo4jTemplate.findAll(
            """
            MATCH (m:Movie {status: $status})
            RETURN m
            ORDER BY m.title
            """,
            Map.of("status", "PUBLISHED"),
            Movie.class);
}
```

Choose the template when the rest of the application needs real domain entities: calling business methods on the entity, continuing operations with a repository, or working with an SDN-mapped graph. If relationships are needed, ensure the query returns the node/relationship structure required by SDN's mapping; `RETURN m` does not mean every reachable node is automatically loaded.

### Entity mapping does not mean loading the entire graph

An entity may declare multiple `@Relationship` fields. A query that only reads one node or returns only part of a pattern does not automatically load every relationship of that node. Mapped data depends on what Cypher returns and how SDN processes the result.

If a use case needs `Movie` together with its `Actor` participants, design the query and return clause so SDN receives the required graph segment. Test mapping against a real Neo4j instance or Testcontainers, especially when relationship properties are involved. Do not assume a returned entity always contains the full graph.

## 3. When results fall outside entities: choose Neo4jClient

A report may need computed data with no corresponding entity in the domain:

- Total number of reviews for a movie.
- Average rating score.
- Number of participating actors.
- A display label combined from multiple properties.
- Values grouped or aggregated by month.

There is no need to create a fake entity just to hold report results. Declare a DTO representing the exact query data:

```java
public record MovieReviewSummary(
        String title,
        Long reviewCount,
        Double averageScore) {
}
```

Use `Neo4jClient` to read aliased columns and map directly to the DTO:

```java
public Optional<MovieReviewSummary> findReviewSummary(String movieId) {
    return neo4jClient.query("""
            MATCH (m:Movie {id: $id})
            OPTIONAL MATCH (m)<-[:REVIEWED]-(r:Review)
            RETURN m.title AS title,
                   count(r) AS reviewCount,
                   avg(r.score) AS averageScore
            """)
            .bind(movieId).to("id")
            .fetchAs(MovieReviewSummary.class)
            .mappedBy((typeSystem, record) -> new MovieReviewSummary(
                    record.get("title").asString(),
                    record.get("reviewCount").asLong(),
                    record.get("averageScore").isNull()
                            ? null
                            : record.get("averageScore").asDouble()))
            .one();
}
```

The result is `Optional<MovieReviewSummary>` because if no matching `Movie` node exists, there is no record. If the movie exists but has no reviews yet, `count(r)` is `0` and `avg(r.score)` is `null`. The mapper explicitly handles the null case before converting to `Double`.

`fetchAs(MovieReviewSummary.class)` declares the result type the client will produce. `mappedBy(...)` defines how to convert a Driver `Record` into the DTO. The aliases `title`, `reviewCount`, and `averageScore` form the contract between Cypher and the mapper; changing an alias requires updating the mapper accordingly.

## 4. Neo4jClient for scalars and lists of values

If the result is just a single value, there is no need to declare an entity or DTO:

```java
public Optional<Long> countPublishedMovies() {
    return neo4jClient.query("""
            MATCH (m:Movie {status: $status})
            RETURN count(m) AS total
            """)
            .bind("PUBLISHED").to("status")
            .fetchAs(Long.class)
            .mappedBy((typeSystem, record) -> record.get("total").asLong())
            .one();
}
```

For a list of titles:

```java
public List<String> findMovieTitles(String status) {
    return neo4jClient.query("""
            MATCH (m:Movie {status: $status})
            RETURN m.title AS title
            ORDER BY title
            """)
            .bind(status).to("status")
            .fetchAs(String.class)
            .mappedBy((typeSystem, record) -> record.get("title").asString())
            .all();
}
```

These are results where SDN does not need to instantiate a `Movie` entity. Using direct return types helps the repository or query service API clearly reflect the data received by callers.

## 5. Reading data types from a Record

`Neo4jClient`'s mapper receives `Record` and `TypeSystem`. Each column in the record is accessed by its alias in `RETURN`, then converted from a Neo4j `Value` into the appropriate Java type.

| Neo4j Value | Common accessor | Notes |
|---|---|---|
| String | `asString()` | Use only when the column holds a non-null string value |
| Integer | `asLong()` or `asInt()` | Choose the type matching the value range |
| Floating-point | `asDouble()` | Check for null with aggregate results like `avg` |
| Boolean | `asBoolean()` | Verify alias and return type |
| Date | `asLocalDate()` | Matches Neo4j `DATE` property |
| Local date-time | `asLocalDateTime()` | Carries no time-zone information |
| Map | `asMap()` or read keys individually | Check nested value types |
| List | `asList(...)` | Requires an element mapper if elements are complex structures |
| Node / Relationship | Corresponding Driver conversion API | Does not automatically become an SDN entity just by retrieving a Node |

For nullable columns, use `Value.isNull()` before calling a type-conversion accessor:

```java
Double score = record.get("averageScore").isNull()
        ? null
        : record.get("averageScore").asDouble();
```

Do not blindly call `asString()` or `asLong()` on every column. If Cypher returns `null`, an unexpected type, or an alias changes, the mapper may throw an error. An explicit mapper surfaces errors right at the data boundary and makes them easy to diagnose.

## 6. DTOs with nested structures

`Neo4jClient` is useful when a query returns a non-entity graph structure, such as a list of credits collected into one column. You can use a Cypher map projection:

```cypher
MATCH (m:Movie {id: $id})
OPTIONAL MATCH (a:Actor)-[credit:ACTED_IN]->(m)
RETURN m.title AS title,
       collect({
           actorName: a.name,
           characterName: credit.characterName,
           billingOrder: credit.billingOrder
       }) AS credits
```

Java DTOs can represent the structure:

```java
public record ActingCreditView(
        String actorName,
        String characterName,
        Integer billingOrder) {
}

public record MovieCastView(
        String title,
        List<ActingCreditView> credits) {
}
```

The mapper reads `credits` as a list of maps and converts each element into an `ActingCreditView`. When using nested result structures, check the case where `OPTIONAL MATCH` finds no actors: `collect` can contain a map of null values depending on the expression. You can filter null elements directly in Cypher or skip them in the mapper so the DTO gets a genuinely empty collection.

Do not treat this DTO as a `Movie` entity or pass it to `movieRepository.save(...)`. It is a read shape designed specifically for a screen or API response.

## 7. Same use case: template or client?

Consider two requirements on the same `Movie` node:

**Requirement A — fetch movie for editing**

The application needs the `Movie` entity, enforces domain rules, and updates state. Use `Neo4jTemplate` or a repository:

```java
Movie movie = neo4jTemplate.findOne(
        "MATCH (m:Movie {id: $id}) RETURN m",
        Map.of("id", movieId),
        Movie.class)
    .orElseThrow(() -> new IllegalArgumentException("Movie not found"));

movie.publish();
movieRepository.save(movie);
```

This is an entity/domain flow. The entity must be loaded sufficiently for the business rules enforced by `publish()`.

**Requirement B — return data for a dashboard**

The dashboard only needs the title, review count, and average score. Use `Neo4jClient` with the `MovieReviewSummary` DTO. The query returns only the needed columns, and the mapper constructs the DTO. Do not load full `Movie`, `Review`, or relationship graphs if the dashboard performs no domain operations on those entities.

| Question | If the answer is "yes" | Recommended choice |
|---|---|---|
| Does the caller need a domain entity to continue operating on? | Yes | `Neo4jTemplate` |
| Should SDN map relationships per entity metadata? | Yes | `Neo4jTemplate`, with a query returning the needed graph |
| Is the result a number, string, or boolean? | Yes | `Neo4jClient` |
| Is the result an aggregate, report, or screen-specific DTO? | Yes | `Neo4jClient` |
| Does Cypher return columns with aliases differing from entity properties? | Yes | Usually `Neo4jClient` |
| Do you need per-record mapper control or nested structures? | Yes | `Neo4jClient` |

## 8. Placing the query API in the right layer

Do not let controllers call `Neo4jClient` directly and read individual columns themselves. Place queries in a repository fragment or query service to keep data access responsibilities centralized.

Example interface for reporting:

```java
public interface MovieReportRepository {
    Optional<MovieReviewSummary> findReviewSummary(String movieId);
}
```

The fragment implementation class can receive `Neo4jClient` via its constructor. The `findReviewSummary` method places the Cypher query and mapper as in the example in section 3. If the fragment is attached to `MovieRepository`, declare `extends MovieReportRepository`. If the report is not tightly coupled to the `Movie` aggregate, a dedicated query service or specialized repository is also a reasonable choice.

Layering rules:

- Controllers receive requests and return response DTOs.
- Services coordinate business logic and transactions.
- Repositories/fragments or query services execute Cypher, bind parameters, and map results.
- DTOs/projections represent read data shapes; entities represent the domain model.

## 9. Parameter binding and query safety

`Neo4jClient` provides a parameter-binding API:

```java
neo4jClient.query("""
        MATCH (m:Movie)
        WHERE m.title = $title
        RETURN m.title AS title
        """)
    .bind(title).to("title")
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) -> record.get("title").asString())
    .all();
```

Do not concatenate user values into Cypher strings. Parameters separate query structure from values, prevent injection through literals, and allow the database to reuse query plans when structure stays stable.

Parameters can only substitute values, not labels, relationship types, or property names directly. If structure must vary per request, use an allowlist to map the choice to one of the application-controlled expressions or queries.

## 10. Transactions: both APIs can participate in Spring transactions

When using Spring-managed `Neo4jTemplate` or `Neo4jClient` beans, operations can participate in the active Spring transaction. Place the transaction boundary at the service when a use case comprises multiple queries:

```java
@Transactional(readOnly = true)
public MovieReviewSummary loadSummary(String movieId) {
    return reportRepository.findReviewSummary(movieId)
            .orElseThrow(() -> new IllegalArgumentException("Movie not found"));
}
```

For write operations, use the default read/write `@Transactional`. `readOnly = true` fits read flows; do not mark a service containing `CREATE`, `MERGE`, `SET`, `REMOVE`, or `DELETE` as read-only.

`Neo4jClient` does not mean a separate transaction outside Spring. It integrates with SDN's transaction infrastructure. This differs from opening a `Session` manually and calling `executeRead`/`executeWrite` via the Driver API directly: Driver-managed transactions do not automatically join Spring transactions.

## 11. Performance and returned data volume

Choosing client or template does not determine performance on its own. What matters is whether the query reads too many nodes, relationships, or properties compared to actual needs.

- Use the template when you genuinely need entities and the graph portion serving domain rules.
- Use the client when you only need specific columns, aggregates, or DTOs.
- Avoid loading large entity graphs just to get a count or average.
- Avoid N+1 queries when a DTO needs data from multiple nodes; consider combining patterns and aggregations into one query.
- Use indexes/constraints for appropriate search predicates.
- Inspect Cypher and execution plans with `EXPLAIN`/`PROFILE` on representative data.
- Do not expose raw nodes/relationships to the API layer if callers only need a stably structured DTO.

`Neo4jClient` lets you select exact returned columns, at the cost of making the mapper the application's responsibility. `Neo4jTemplate` reduces entity mapping code, but should not be used to force every report into a domain entity.

## 12. Common pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Using `Neo4jTemplate` to map aggregates into an ill-fitting entity | Entity has fields not reflecting domain data, hard to use and risky to save | Return a DTO using `Neo4jClient` |
| Creating fake entities solely to hold `count` or `avg` | Mixes reporting data with the domain model | Create a dedicated DTO/projection |
| Using `Neo4jClient` without aliases or reading the wrong alias in mapper | Runtime error or misaligned column data | Define clear aliases and test the mapper |
| Calling `asString()` on a potentially null value | Conversion failure | Check `Value.isNull()` first |
| Assuming `Neo4jTemplate` automatically loads all relationships | Entity graph lacks required data | Design the query to return enough of the graph and test mapping |
| Using `Neo4jClient` and returning `Record` to the controller | API layer becomes coupled to the Driver and query structure | Map to DTOs inside the repository/query service |
| Concatenating request data into Cypher | Injection risk and syntax errors | Bind parameters |
| Using a Driver session directly inside a Spring transaction expecting joint commit | The two transactions do not coordinate automatically | Use `Neo4jClient`/`Neo4jTemplate` or manage Driver transactions separately |
| Loading large entities solely for reporting | Wastes I/O and memory | Select only needed columns with `Neo4jClient` |

## 13. API selection checklist

1. Is the result an entity declared with `@Node`?
2. Does the caller need domain behavior or to persist the entity further?
3. Does the query return sufficient nodes/relationships required for entity mapping?
4. Is the result actually a scalar, count, average, report, or DTO?
5. Do returned columns have stable aliases?
6. Does the mapper handle `null`, numeric types, date/time types, and collections?
7. Does the query use parameters for all input values?
8. Are queries placed in a repository/query service and transactions on the service?
9. Are there integration tests verifying mapping and results against a real Neo4j instance?
10. Does the query load only the amount of data the caller needs?

## 14. Self-check

1. What is the main difference between mapping in `Neo4jTemplate` and `Neo4jClient`?
2. When should `Neo4jTemplate.findOne` or `findAll` be used?
3. Why are `count`, `avg`, or reporting DTO results well suited for `Neo4jClient`?
4. What steps does `fetchAs(...).mappedBy(...)` handle?
5. Why should you define explicit aliases in `RETURN`?
6. How do you handle a potentially null column in a `Record`?
7. Why should you avoid returning `Record` directly to controllers?
8. Does `Neo4jClient` participate in Spring transactions? How does it differ from manual Driver transactions?
9. When a query returns an entity with relationships, why must you verify the returned graph structure?
10. Which criteria help choose an API based on requirements rather than merely Cypher query length?

Once you distinguish entity results from results outside the domain model, you can use `Neo4jTemplate` to leverage SDN mapping, use `Neo4jClient` to control DTOs and aggregated data, and keep transactions and queries in the right layers of a Spring Data Neo4j application.

## References

- [Spring Data Neo4j Reference — Neo4jTemplate and Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Neo4j Java Driver — Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Spring Data Neo4j Reference — Object mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping.html)
