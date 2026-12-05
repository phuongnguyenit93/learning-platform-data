# When to Use Repositories, Neo4jTemplate, Neo4jClient, or the Direct Driver?

Spring Data Neo4j (SDN) offers multiple ways to access Neo4j because applications vary in complexity. Sometimes you only need to save and load a node entity; sometimes you need to execute a multi-branch Cypher query and map the result to a DTO; and other times you need direct control over a Neo4j Java Driver session or transaction.

The four common choices are repositories, `Neo4jTemplate`, `Neo4jClient`, and the direct driver. They are not mutually interchangeable replacements for one another. The deciding factor is whether the application layer needs to work with SDN-mapped entities, write flexible Cypher, or exercise driver-level control.

## Quick Selection Table

| Option | Use When | Strengths | Considerations |
| --- | --- | --- | --- |
| Repository | Business logic centers on aggregates/entities and CRUD operations or queries with a stable structure | Declarative, readable API; built-in integration with SDN's entity model and Spring transactions | Not well suited for stuffing lots of dynamic queries or handling complex custom Cypher results |
| `Neo4jTemplate` | Programmatic entity operations are needed where repositories cannot cleanly express the processing flow | Uses SDN's mapping context when saving, finding, and managing entities | Not the most convenient option for reading individual columns or mapping an arbitrary reporting result |
| `Neo4jClient` | Control over Cypher and result shape is needed, such as projections, aggregations, or DTOs | Flexible query API, parameter binding, and per-record mapping | The query author is explicitly responsible for Cypher structure and result mapping |
| Direct Neo4j Java Driver | Low-level driver APIs or manual session/transaction control are needed | Full access to driver capabilities | Must manually manage session lifecycles, data mapping, and coordination with Spring transactions |

For most standard business logic, start with a repository. Move to a lower-level abstraction only when specific requirements show that repositories no longer express the intent clearly or do not provide sufficient control.

## 1. Repository: Default Choice for Entity-Based Operations

A repository is suitable when a business operation can be described as actions on an entity or aggregate root: create, save, find by ID, delete, paginate, sort, and query by properties. SDN provides `Neo4jRepository` to combine CRUD operations with node and relationship mapping.

For example, suppose an application manages movies and actors. `Movie` is a node entity, and the `ACTED_IN` relationship connects `Person` to `Movie`:

```java
public interface MovieRepository extends Neo4jRepository<Movie, String> {

    List<Movie> findByTitleContaining(String fragment);

    @Query("""
        MATCH (m:Movie)<-[:ACTED_IN]-(p:Person {name: $personName})
        RETURN DISTINCT m
        ORDER BY m.released DESC
        """)
    List<Movie> findMoviesForActor(@Param("personName") String personName);
}
```

`findByTitleContaining` is a query derived from the method name and entity properties. For queries with a fixed Cypher structure, `@Query` lets you explicitly write the graph path and return node `m` for SDN to map into `Movie`.

Choose a repository when:

- Most methods serve a specific entity or aggregate root.
- Queries are based on entity properties, or have a fixed Cypher statement that is easy to name and test.
- Expected results are mainly entities or projections with a stable structure.
- You want to keep the persistence layer readable and let Spring manage repository integration.

Using a repository does not mean every query must be derived from method names. `@Query` handles many custom Cypher cases. However, if a query varies across many runtime conditions, returns a data structure completely different from an entity, or needs to coordinate multiple query steps, consider a custom repository fragment using `Neo4jTemplate` or `Neo4jClient`. That approach usually keeps responsibilities clearer than stuffing too many specialized methods into a single interface.

## 2. `Neo4jTemplate`: Programmatic Entity Operations

`Neo4jTemplate` is appropriate when you still want to leverage SDN's mapping context but need to control the persistence flow in Java code. It provides operations such as saving entities and finding entities by ID; SDN handles converting between Java objects and node/relationship data according to the declared metadata.

For example, a service might receive an entity from multiple processing steps and then save or load an entity along a specific business branch:

```java
@Service
public class MovieCatalog {

    private final Neo4jTemplate neo4jTemplate;

    public MovieCatalog(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    public Movie save(Movie movie) {
        return neo4jTemplate.save(movie);
    }

    public Optional<Movie> findById(String id) {
        return neo4jTemplate.findById(id, Movie.class);
    }
}
```

In this example, the service does not need to write Cypher statements manually to save `Movie`. The template uses entity metadata to perform the persistence operation. This is useful when the operation is decided dynamically inside a service or within a custom repository implementation, rather than fitting a fixed repository method.

Choose `Neo4jTemplate` when:

- You need to perform entity operations step-by-step or conditionally in Java code.
- You want to use SDN's mapping and metadata to save, find, or manipulate entities.
- You are implementing a custom repository fragment and want to expose an entity-oriented API to the rest of the application.

If the main requirement is running a custom Cypher query and reading result columns, `Neo4jClient` usually expresses that intent more directly. Nor does the template automatically turn an entity model into a good graph model: you still need to declare nodes, IDs, and relationships suited to the domain.

## 3. `Neo4jClient`: Controlling Cypher and Result Mapping

`Neo4jClient` is the right choice when Cypher is central to the operation. It allows binding parameters, executing the query, and mapping each record to the desired result type. This is useful for queries traversing multiple node or relationship types, aggregation queries, reports, and projections that do not need to load full entities.

For example, a statistics screen needs movie titles along with the number of participating actors. This result is a DTO, not necessarily a `Movie` entity:

```java
public record MovieStats(String title, long actorCount) {}
```

```java
@Service
public class MovieStatistics {

    private final Neo4jClient neo4jClient;

    public MovieStatistics(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Collection<MovieStats> findMovieStats() {
        return neo4jClient.query("""
                MATCH (m:Movie)
                OPTIONAL MATCH (p:Person)-[:ACTED_IN]->(m)
                RETURN m.title AS title, count(p) AS actorCount
                ORDER BY actorCount DESC
                """)
            .fetchAs(MovieStats.class)
            .mappedBy((typeSystem, record) -> new MovieStats(
                record.get("title").asString(),
                record.get("actorCount").asLong()
            ))
            .all();
    }
}
```

`OPTIONAL MATCH` preserves movies without actors yet; `count(p)` returns the number of actors found. `mappedBy` explicitly specifies how to convert each record into `MovieStats`. As a result, the query returns only the two values the screen needs instead of loading the entire related entity graph.

When passing input values, bind them as Cypher parameters:

```java
neo4jClient.query("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        WHERE p.name = $personName
        RETURN m.title AS title
        """)
    .bind(personName).to("personName")
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) -> record.get("title").asString())
    .all();
```

Parameter binding separates input data from the query string and avoids concatenating user data directly into Cypher. Parameters are suitable for values such as names, IDs, dates, or numeric thresholds. If structural parts of the query must change, such as label names or relationship types, restrict choices using an allowlist and validate input; do not treat those structural elements as ordinary parameter values.

Choose `Neo4jClient` when:

- Queries require multi-step `MATCH`, `OPTIONAL MATCH`, `WITH`, `UNWIND`, or aggregations.
- Results are scalars, maps, or DTOs assembled from multiple fields.
- Queries need to be constructed from business parameters and you want explicit control over the Cypher sent to the database.
- You want to avoid loading a large entity graph when only a portion of the data is needed for an API or report.

If multiple client queries serve the same business concept, place them behind a custom repository or a dedicated service. This keeps Cypher centralized and shields callers from graph structure details.

## 4. Direct Neo4j Java Driver: When Low-Level Control Is Required

SDN is built on top of the Neo4j Java Driver. In a Spring application, `Neo4jClient` typically already provides ample capability to run Cypher while staying aligned with Spring configuration and transactions. Only use `Driver` directly when a specific requirement demands low-level APIs that SDN abstractions do not expose conveniently, or when Neo4j access sits outside SDN's normal persistence flow.

The following example uses the transaction function API of Java Driver 5.x to read results:

```java
public List<String> findPersonNames(Driver driver, String name) {
    try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {
        return session.executeRead(tx ->
            tx.run("""
                    MATCH (p:Person)
                    WHERE p.name = $name
                    RETURN p.name AS name
                    """, Map.of("name", name))
                .list(record -> record.get("name").asString())
        );
    }
}
```

This code works directly with `Session`, `Transaction`, and `Record`. Because it bypasses SDN mapping, the application itself decides how to read each `Value` and convert the results. Specific APIs may differ across Java Driver versions; check the example against the exact version your project uses.

Choose the direct driver when:

- You need fine-grained control over session configuration, transactions, or Java Driver-specific features.
- You have Neo4j integration code independent of SDN's entity and repository model.
- You are building a low-level infrastructure component where manual mapping and resource management are explicitly intended.

`Driver` is a long-lived, thread-safe shared object; `Session` should not be shared concurrently across threads and must be closed after use. In Spring, inject the configured `Driver` bean rather than creating a new driver per request. Every directly opened session and transaction must have a clearly managed lifecycle.

In particular, do not assume a transaction opened directly via the driver will automatically join a Spring-managed `@Transactional` transaction. If a business flow mixes repository/template/client calls with a manually opened session, explicitly verify whether they share the same transaction. If not, part of the operations may commit while the rest roll back. When a unified Spring transaction is needed, prefer repositories, `Neo4jTemplate`, or `Neo4jClient` configured with `Neo4jTransactionManager`; only use a session directly after clearly designing and verifying transaction coordination.

## 5. Choosing Based on the Business Scenario

You can apply the following decision order:

1. **Operating primarily on an entity or aggregate root?** Use a repository. Start with CRUD and derived queries; add `@Query` for static, easy-to-follow Cypher.
2. **Need to manipulate entities via a flexible Java flow?** Use `Neo4jTemplate` to continue leveraging SDN mapping.
3. **Need custom graph queries or non-entity results?** Use `Neo4jClient` to write Cypher, bind parameters, and map records to DTOs.
4. **Need low-level driver session/transaction APIs?** Use the Java Driver directly, while taking explicit responsibility for resources, mapping, and transactions.

One application can combine multiple options. For example, `MovieRepository` serves CRUD operations; `Neo4jClient` powers statistics queries; and a custom repository uses `Neo4jTemplate` for a specialized entity persistence flow. These components can still collaborate within the same service. For operations requiring atomicity, place the transaction boundary in the service and consistently use SDN's transaction manager configuration.

Do not choose an abstraction solely by line count. A long Cypher query inside `@Query` can still be appropriate if it is stable and tightly bound to the repository. Conversely, a short reporting query returning a DTO can be clearer when placed in an adapter using `Neo4jClient`. Let the API express the business intent accurately and keep query details where they are easiest to maintain.

## 6. Checklist During Implementation

**Entity and relationship mapping.** Repositories and templates work off SDN entity metadata. Declare IDs, labels, and `@Relationship` to match the actual graph. When using `Neo4jClient` or the direct driver, Cypher results must be mapped explicitly; do not assume every record automatically becomes a complete graph entity.

**Transaction boundaries.** Repository, template, and client operations configured with SDN's transaction manager can participate in Spring transactions. Place `@Transactional` at the business boundary that must commit or roll back together. With the direct driver, verify how sessions and transactions are created, used, and closed to avoid accidentally splitting one business operation into multiple transactions.

**Parameterization and query safety.** Use Cypher parameters for input data. Avoid concatenating user input strings into query strings. If query structure must vary based on choices, use branching or an allowlist of approved elements.

**Query performance.** Choosing repository, template, or client does not by itself determine whether a query is fast or slow. Return only the fields needed, limit result sizes, consider pagination when appropriate, create indexes or constraints for frequently looked-up properties, and use `EXPLAIN` or `PROFILE` to inspect execution plans. For graph queries, pay attention to how many nodes and relationships are expanded, and avoid accidentally returning the entire graph when a screen only needs a few properties.

**Reactive applications.** If the entire data layer uses reactive APIs, choose the corresponding reactive components such as `ReactiveNeo4jRepository`, `ReactiveNeo4jTemplate`, and `ReactiveNeo4jClient`, and keep the processing pipeline non-blocking. Do not make blocking calls to imperative driver APIs inside a reactive pipeline.

The examples above illustrate common APIs of Spring Data Neo4j and the Neo4j Java Driver. Package names, return types, and certain methods may vary across SDN/Driver versions; always use your project's actual dependency versions as the reference when implementing.

## Conclusion

Use repositories as the starting point for entity-based persistence; use `Neo4jTemplate` when you need programmatic control over entity operations in Java; use `Neo4jClient` when you need control over Cypher and result mapping; and access the driver directly only when low-level control is required. Choosing the right abstraction makes your node/relationship model, queries, and transaction boundaries easier to understand, test, and maintain.
