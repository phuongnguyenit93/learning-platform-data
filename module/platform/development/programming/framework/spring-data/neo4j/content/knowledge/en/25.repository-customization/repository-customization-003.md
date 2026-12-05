# Using Neo4jTemplate for Entities and Neo4jClient for Custom Results

When extending a Spring Data Neo4j repository, some queries still return entities belonging to the domain model, while others return reporting data or aggregated results that do not correspond to a single node. Choosing the right API for each result type keeps code readable and preserves proper mapping behavior.

`Neo4jTemplate` is suitable when a custom query still needs to return entities mapped according to Spring Data Neo4j metadata. `Neo4jClient` is suitable when results have a custom shape, such as a DTO containing node names, relationship types, or aggregated values. Both APIs can be used within the same custom repository fragment and both integrate with Spring transaction management.

## 1. Distinguishing the Two Access Levels

Spring Data Neo4j provides multiple ways to access data. Repositories handle CRUD and common queries; custom repository fragments add specialized behavior; underneath those layers, `Neo4jTemplate` and `Neo4jClient` address two distinct needs.

| Criterion | `Neo4jTemplate` | `Neo4jClient` |
|---|---|---|
| Focus | Entities and mapped domain model | Records and custom query results |
| Input | ID, domain type, Cypher or Cypher-DSL statement with parameters | Cypher query with parameters |
| Output | Entity/domain type mapped by SDN | Map by alias or application-mapped custom type |
| Mapping | Uses SDN entity metadata, converters, and relationship mapping rules | Application controls mapping via `fetchAs(...).mappedBy(...)` |
| Best suited for | Custom queries returning full entities | DTOs, flat projections, statistics, or non-entity data |
| Transactions | Participates in Spring transactions | Integrates with Spring transaction management |

Simple selection rule: if the result is `Movie`, `Person`, or another entity that SDN should manage, consider `Neo4jTemplate`. If the result is `RelationSummary`, `DashboardRow`, or a read-only structure, consider `Neo4jClient`.

## 2. Organizing Custom Repositories with Fragments

A custom repository fragment consists of an interface declaring the capability and an implementation class. The main repository extends the fragment interface to combine that capability with built-in CRUD.

Suppose the application has a movie entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    private String title;

    private String tagline;

    // constructors, getters and setters
}
```

And a person entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personId;

    private String name;

    // constructors, getters and setters
}
```

Declare the fragment interface with two result types:

```java
import java.util.Collection;
import java.util.List;

import org.springframework.transaction.annotation.Transactional;

public interface MovieSearchFragment {

    @Transactional(readOnly = true)
    List<Movie> findMoviesForPeople(Collection<String> personIds);

    @Transactional(readOnly = true)
    Collection<RelationSummary> findRelationsToMovie(String title);
}
```

`findMoviesForPeople` returns `Movie` entities; `findRelationsToMovie` returns `RelationSummary` DTOs. Both methods can reside in the same fragment because they serve the movie search feature group.

The main repository simply extends the fragment:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface MovieRepository
        extends Neo4jRepository<Movie, String>, MovieSearchFragment {
}
```

Spring Data Neo4j composes the fragment implementation into the repository at startup. By default convention, the implementation class is named after the fragment plus the `Impl` suffix—here, `MovieSearchFragmentImpl`.

## 3. Using Neo4jTemplate When Results Are Entities

Suppose you need to find movies featuring people whose IDs are in `personIds`. The custom query still returns `Movie` nodes, so `Neo4jTemplate` can be used to let SDN map results according to entity metadata:

```java
import org.springframework.data.neo4j.core.Neo4jClient;
import java.util.Collection;
import java.util.List;
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jTemplate;

class MovieSearchFragmentImpl implements MovieSearchFragment {

    private final Neo4jTemplate neo4jTemplate;
    private final Neo4jClient neo4jClient;

    MovieSearchFragmentImpl(
            Neo4jTemplate neo4jTemplate,
            Neo4jClient neo4jClient) {
        this.neo4jTemplate = neo4jTemplate;
        this.neo4jClient = neo4jClient;
    }

    @Override
    public List<Movie> findMoviesForPeople(Collection<String> personIds) {
        String query = """
            MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
            WHERE p.personId IN $personIds
            RETURN DISTINCT m
            ORDER BY m.title
            """;

        Map<String, Object> parameters = Map.of("personIds", personIds);
        return neo4jTemplate.findAll(query, parameters, Movie.class);
    }

    // The Neo4jClient method is shown in the next section.
}
```

`findAll(query, parameters, Movie.class)` instructs the template to execute Cypher and map returned nodes to `Movie`. Converters, identifiers, and entity metadata are applied by SDN according to the active configuration.

In the example, `RETURN DISTINCT m` returns movie nodes for mapping. If additional relationships of `Movie` need to be populated, the query must return all nodes and relationships required for graph mapping. Never load a partially hydrated entity and use it as complete state for writing back, because unhydrated relationships may be unintentionally deleted or overwritten.

If `personIds` can be empty, handle that case before calling the template—for example, by returning `List.of()`. This avoids running an unnecessary query and makes the semantics of an empty input list explicit in the API.

## 4. Using Neo4jClient When Results Are Not Entities

Suppose you need to know which people have a relationship with a movie and the corresponding relationship type. The result is neither a `Person` nor a `Movie` node; each row is a pair of `name` and `relationshipType`.

Define the DTO:

```java
public record RelationSummary(
    String name,
    String relationshipType
) {}
```

Implement the method using `Neo4jClient`:

```java
import org.springframework.data.neo4j.core.Neo4jClient;

@Override
public Collection<RelationSummary> findRelationsToMovie(String title) {
    return neo4jClient.query("""
        MATCH (people:Person)-[relatedTo]-(:Movie {title: $title})
        RETURN people.name AS name,
               type(relatedTo) AS relationshipType
        ORDER BY name, relationshipType
        """)
        .bind(title).to("title")
        .fetchAs(RelationSummary.class)
        .mappedBy((typeSystem, record) -> new RelationSummary(
            record.get("name").asString(),
            record.get("relationshipType").asString()
        ))
        .all();
}
```

Place this method inside `MovieSearchFragmentImpl` declared in the previous section; this completes the implementation of the same class.

Steps in the fluent API:

1. `query(...)` accepts the Cypher query.
2. `bind(title).to("title")` binds the Java value to the `$title` parameter.
3. `fetchAs(RelationSummary.class)` declares the desired result type.
4. `mappedBy(...)` receives each `Record` and converts aliased columns into the DTO.
5. `all()` executes the query and returns all mapped results.

`type(relatedTo)` returns the relationship type name, such as `ACTED_IN` or `DIRECTED`. The `name` and `relationshipType` aliases must match the column names read by the mapper. Because the DTO is solely a read result, there is no need to annotate it with `@Node` or treat it as a persistent entity.

## 5. Using Records and the Neo4j Type System When Mapping

In `mappedBy`, the callback receives `typeSystem` and `record`. `record` allows reading each column by alias; `typeSystem` provides Neo4j type information when flexible conversion is needed.

Example query with a nullable value:

```java
public record PersonScore(String name, Double score) {}

Collection<PersonScore> scores = neo4jClient.query("""
    MATCH (p:Person)
    OPTIONAL MATCH (p)-[r:REVIEWED]->(:Movie)
    RETURN p.name AS name,
           avg(r.score) AS score
    """)
    .fetchAs(PersonScore.class)
    .mappedBy((typeSystem, record) -> new PersonScore(
        record.get("name").asString(),
        record.get("score").isNull()
            ? null
            : record.get("score").asDouble()
    ))
    .all();
```

`avg()` can return null when there are no valid scores. Therefore, the DTO uses `Double` instead of primitive `double`, and the mapper checks `isNull()` before calling `asDouble()`.

For complex data types, check for null and actual type before calling conversion methods such as `asString()`, `asLong()`, or `asLocalDate()`. Never assume every column always has a value just because initial test records are fully populated.

## 6. Reading Maps When the Result Structure Is Truly Dynamic

If you need to read aliased data without creating a DTO yet, `Neo4jClient` can return maps:

```java
Collection<Map<String, Object>> rows = neo4jClient.query("""
    MATCH (p:Person)-[r]->(m:Movie {title: $title})
    RETURN p.name AS personName,
           type(r) AS relationshipType,
           m.title AS movieTitle
    """)
    .bind(title).to("title")
    .fetch()
    .all();
```

Each map contains values keyed by column names from `RETURN`. This is useful for dynamic reports or internal tools handling varied result shapes. For public APIs with a stable structure, DTOs are usually safer because data types and field names are checked in Java code.

`Neo4jClient` also supports `fetchAs(...)` combined with `mappedBy(...)` to control conversion. Prefer that approach when you need a specific result type, null handling, or Neo4j Driver-specific types.

## 7. Why Not Use Neo4jTemplate for All Results?

`Neo4jTemplate` is designed to work with mapped domain objects. It requires a target entity type and uses SDN metadata to construct the object graph. This is very convenient when the result matches the domain model.

However, a query may return data that does not represent an entity:

- Counts of relationships by type.
- Total revenue or average scores.
- Node names paired with relationship types.
- A path or set of computed properties.
- An aggregated report row spanning multiple nodes and relationships.

Do not create a `@Node` class just to hold a transient report row. DTOs and `Neo4jClient` mappers accurately convey that the data is read-only. They also prevent a report object from being mistakenly used as an entity to write back to Neo4j.

## 8. Why Not Use Neo4jClient for All Entity Operations?

`Neo4jClient` provides fine-grained control over each record, but the application must map columns and manage result structure manually. If the goal is simply reading a `Person` or saving a `Movie` in the domain model, converting every property and relationship by hand duplicates work SDN already handles.

When using `Neo4jTemplate`, the application can leverage:

- Entity metadata and mapping context.
- Registered converters.
- ID and relationship property mapping.
- Domain-type entity mapping.
- Domain operations such as `findById`, `findAll`, `save`, `saveAll`, `count`, and `delete`.

Use `Neo4jClient` when the result or operation requires record-level control. If you only need a custom query returning entities, the template is usually more concise.

## 9. Both APIs Participate in Spring Transactions

Both `Neo4jTemplate` and `Neo4jClient` provided by Spring Data Neo4j integrate with Spring transaction management. When a custom repository fragment is called within a `@Transactional` method, operations through both APIs can participate in the active transaction.

Example of a read-only fragment:

```java
@Transactional(readOnly = true)
public interface MovieSearchFragment {
    List<Movie> findMoviesForPeople(Collection<String> personIds);
    Collection<RelationSummary> findRelationsToMovie(String title);
}
```

For methods that write data, use the default read-write transaction or declare `@Transactional` without `readOnly = true`:

```java
@Transactional
public Movie addMovie(Movie movie) {
    return neo4jTemplate.save(movie);
}
```

Never use a read-only transaction for methods that perform writes. In a Neo4j cluster, marking read flows as read-only also allows the system to route read queries appropriately across primary/secondary topology.

An important distinction: if you inject the Neo4j Java Driver directly and open a session/transaction manually, that transaction is managed by the Driver and does not automatically join a Spring transaction. If you need custom mapping while keeping Spring transactions, prefer `Neo4jClient`.

## 10. Combining Multiple Fragments in the Same Repository

A repository can compose multiple fragments grouped by responsibility. Example:

```java
public interface MovieRepository extends
        Neo4jRepository<Movie, String>,
        MovieSearchFragment,
        MovieStatisticsFragment {
}
```

Each fragment has its own interface and implementation:

```text
MovieSearchFragment.java
MovieSearchFragmentImpl.java
MovieStatisticsFragment.java
MovieStatisticsFragmentImpl.java
MovieRepository.java
```

Spring Data Neo4j discovers implementations by naming convention and composes them into the repository proxy. Constructor injection is used to receive `Neo4jTemplate`, `Neo4jClient`, or other required beans; `@Autowired` is unnecessary when there is only a single constructor.

Multiple methods can be placed in one fragment if they share a single responsibility. When a fragment grows too large or mixes domain operations with reporting, splitting it into smaller fragments improves testability and maintainability.

## 11. Testing Custom Repository Fragments

Integration tests should verify the repository proxy with fragments composed, while confirming both mapping styles:

1. Create `Person`, `Movie` nodes, and `ACTED_IN` relationships in the test database.
2. Call `findMoviesForPeople(...)` and verify the results are `Movie` entities with properly mapped properties.
3. Call `findRelationsToMovie(...)` and verify the DTOs contain the expected `name` and `relationshipType`.
4. Test parameters containing special characters to ensure the query uses parameter binding rather than string concatenation.
5. Verify that queries with no matches return an empty collection.
6. Test nullable properties so the mapper does not fail on null values.
7. Place two operations requiring atomicity in one transaction, intentionally trigger an error, and verify changes are rolled back.

For methods using `Neo4jTemplate`, check entity and necessary relationship mapping. For methods using `Neo4jClient`, check aliases and every DTO field. Do not assert only row counts, since results can have the right count while mapping the wrong columns.

## 12. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Fragment implementation not found | Incorrect class name or package outside scan scope | Use the `Impl` suffix matching the interface name and place it in a scanned package. |
| Template returns entity missing relationships | Cypher does not return enough nodes/relationships for mapping | Include the needed data in the return clause or use an appropriate projection. |
| DTO receives null in a field | Alias does not match the name read by the mapper or property is actually null | Reconcile aliases and handle nulls explicitly. |
| Mapper fails reading numbers or dates | Calling a conversion method incompatible with the actual Neo4j type | Check types using test data and choose the corresponding accessor. |
| Using DTO as an entity for saving | Confusing custom read results with the domain model | Keep DTOs on the read path; use entities or dedicated commands on the write path. |
| Custom query does not join Spring transaction | Using Driver directly with manual session/transaction | Use `Neo4jClient` or perform operations via the template within a Spring transaction. |
| Query returns duplicate rows | Multiple paths produce the same node or DTO | Use `DISTINCT` or aggregate at the appropriate business granularity. |

## 13. API Selection Workflow

1. Determine whether the result is a domain entity or custom read data.
2. If it is an entity, use a repository or `Neo4jTemplate` with an explicit domain type.
3. If it is a DTO, statistics, or custom record, use `Neo4jClient` with stable aliases and an explicit mapper.
4. Place the method in a custom repository fragment if the query belongs to the repository's responsibility and needs reuse.
5. Pass parameters via fluent binding; never concatenate input data into Cypher strings.
6. Use read-only transactions for read queries and read-write transactions for write flows requiring atomicity.
7. Test entity mapping, DTO mapping, nulls, empty results, and rollback behavior.

## 14. Key Takeaways

`Neo4jTemplate` is the right choice for custom queries that still return entities from the domain model. It uses Spring Data Neo4j's mapping context to convert nodes and relationships into Java objects. `Neo4jClient` fits queries returning DTOs, statistics, or custom structures; the application uses `fetchAs(...).mappedBy(...)` to read each record and map the results manually.

Both APIs can live in the same custom repository fragment, composed into the main repository by Spring using the `Impl` naming convention. Both integrate with Spring transaction management. Choose based on result shape: prefer the template for entities; prefer the client for custom read data. This separation keeps domain mapping centralized in SDN and custom result mapping explicit where it is truly needed.

## References

- [Spring Data Neo4j – FAQ: Custom queries, mappings and repository fragments](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j – Neo4jTemplate API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
- [Spring Data Neo4j – Neo4jClient API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jClient.html)
