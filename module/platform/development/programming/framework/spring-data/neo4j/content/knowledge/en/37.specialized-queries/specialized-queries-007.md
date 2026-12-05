# Graph Data Science Integration Boundaries via Client or Procedures

## Objectives

After this lesson, you will be able to:

- Explain the distinct roles of Spring Data Neo4j (SDN) and Neo4j Graph Data Science (GDS).
- Recognize that GDS is a Neo4j-side library providing algorithms through Cypher procedures.
- Call GDS procedures from `Neo4jClient` and map results into application DTOs.
- Distinguish `stream`, `stats`, `mutate`, and `write`.
- Manage graph projection lifecycles in the GDS Graph Catalog.
- Choose among `Neo4jClient`, repository `@Query`, and the Neo4j Java Driver.
- Manage transactions, access privileges, memory, and data consistency.
- Design a GDS integration layer without arbitrarily mixing algorithm outputs into persistence entities.

## 1. SDN and GDS Solve Two Different Problems

Spring Data Neo4j is the persistence layer of a Java application. SDN maps domain objects to nodes, relationships, and properties; it provides repositories, templates, transaction integration, and APIs for running Cypher.

Neo4j Graph Data Science is a graph algorithm library running on the Neo4j side. GDS provides procedures to project graph data into an in-memory graph, run algorithms such as PageRank, community detection, node similarity, or pathfinding, and either return results or write results back to the database.

The two components collaborate over Bolt and Cypher:

~~~text
Spring Application
    |
    +-- Repository / Neo4jTemplate
    |       |
    |       +-- Read and write domain entities
    |
    +-- Neo4jClient
            |
            +-- Sends CALL gds.*(...) via Cypher
                    |
                    v
             Neo4j DBMS + GDS library
                    |
                    +-- Graph Catalog (in-memory graph)
                    +-- Graph algorithms
                    +-- Stream / mutate / write results
~~~

Key boundaries to remember:

- SDN does not contain GDS algorithm implementations.
- `Neo4jClient` does not execute algorithms in the application JVM; it sends Cypher procedure calls to Neo4j.
- GDS runs on the Neo4j server where the GDS library is installed and enabled.
- GDS results can be specialized records, not necessarily `@Node` entities.
- A GDS graph projection is an in-memory structure in the GDS Graph Catalog, not a new set of nodes persisted via a repository.

Therefore, when an application needs PageRank or community detection, treat GDS as a database-side algorithm service and use a client to invoke procedures, receive results, and transform them into a model suited to the application layer.

## 2. Prerequisites for Calling GDS

Before writing Spring code, the Neo4j environment must meet these requirements:

1. The GDS library is installed and compatible with the running Neo4j version.
2. The target database permits calling the required `gds.*` procedures.
3. The connecting account has read privileges on projected data and execution privileges for the procedures.
4. The server has sufficient memory for the graph projection and algorithms.
5. The application connects to the right database, since the graph catalog is managed per database.

You can check available procedures from Neo4j Browser or via a client:

~~~cypher
SHOW PROCEDURES
YIELD name
WHERE name STARTS WITH 'gds.'
RETURN name
ORDER BY name
~~~

You can check the GDS version:

~~~cypher
CALL gds.version()
YIELD version
RETURN version
~~~

If a procedure does not exist or the account is not allowed to call it, the error originates from Neo4j. Adding the Spring Data Neo4j dependency to your application does not automatically install GDS on the DBMS.

For managed Neo4j services, check the available procedure list and GDS support for your specific service, version, and deployment tier. Do not assume every Neo4j environment enables the same set of procedures.

## 3. Typical GDS Workflow

A GDS workflow usually has four stages:

1. **Project:** select the nodes, relationships, and properties needed to build an in-memory graph.
2. **Run:** execute an algorithm on the graph projection.
3. **Consume:** receive results, inspect statistics, or write result properties.
4. **Drop:** release the graph projection when it is no longer needed.

For example, suppose an application has this business graph:

~~~text
(:Person {personId, name})
    -[:KNOWS]->
(:Person {personId, name})
~~~

The application wants to compute PageRank to rank the importance of `Person` nodes. GDS projects `Person` nodes and `KNOWS` relationships into the Graph Catalog, runs PageRank on that graph, and returns scores.

~~~mermaid
flowchart TD
    A["Neo4j database: Person, KNOWS"] --> B["gds.graph.project"]
    B --> C["GDS in-memory graph"]
    C --> D["gds.pageRank.stream / stats / mutate / write"]
    D --> E["Neo4jClient receives procedure results"]
    E --> F["DTO / API response"]
    D --> G["Write properties back to database when using write"]
    C --> H["gds.graph.drop"]
~~~

A graph projection contains only the selected subset of data. It does not automatically include every label, relationship, or property in the database.

In the shorthand `gds.graph.project(graphName, 'Person', 'KNOWS')`, the projection selects only the node label and relationship type; it does not preload properties for algorithms to use as weights. If an algorithm needs properties, declare them in the projection map, for example:

~~~cypher
CALL gds.graph.project(
    $graphName,
    'Person',
    {KNOWS: {properties: 'strength'}}
)
YIELD graphName, nodeCount, relationshipCount
RETURN graphName, nodeCount, relationshipCount
~~~

Weighted algorithms can then reference `relationshipWeightProperty: 'strength'`. Verify that the property exists and has valid data types on the projected relationships.

A projection also does not automatically stay in sync with changes made after projection time. If the application later writes more `Person` nodes or `KNOWS` relationships, the in-memory graph will not reflect those new changes; re-project or use catalog graph-update operations as needed.

A projection stays in memory in the Graph Catalog until dropped, the source database is stopped/dropped, or the DBMS shuts down. Thus, it is a server-side resource that should be managed like a finite-capacity cache.

## 4. Calling Procedures with Neo4jClient

`Neo4jClient` is a convenient integration point when the application already uses SDN. The client provides:

- A fluent API for parameter binding.
- Access to records and the Neo4j type system.
- Custom mapping via `fetchAs(...).mappedBy(...)`.
- Integration with Spring transaction management.

Example creating a graph projection:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Component;

@Component
public class PeopleGraphProjector {

    private final Neo4jClient client;

    public PeopleGraphProjector(Neo4jClient client) {
        this.client = client;
    }

    public GraphProjectionSummary projectPeople(String graphName) {
        return client.query("""
                CALL gds.graph.project(
                    $graphName,
                    'Person',
                    'KNOWS'
                )
                YIELD graphName, nodeCount, relationshipCount
                RETURN graphName, nodeCount, relationshipCount
                """)
            .bind(graphName).to("graphName")
            .fetchAs(GraphProjectionSummary.class)
            .mappedBy((typeSystem, record) ->
                new GraphProjectionSummary(
                    record.get("graphName").asString(),
                    record.get("nodeCount").asLong(),
                    record.get("relationshipCount").asLong()
                )
            )
            .one()
            .orElseThrow();
    }
}
~~~

Result DTO:

~~~java
public record GraphProjectionSummary(
    String graphName,
    long nodeCount,
    long relationshipCount
) {
}
~~~

`graphName` is bound as a parameter value. The procedure name `gds.graph.project` and the structural Cypher parts are fixed in the application.

Never concatenate user input directly into query strings. For graph names, generate internal names according to application rules and enforce access controls; never accept an arbitrary name directly from an incoming request.

If a projection already exists in the Graph Catalog, projecting under the same name can fail. Use unique names per run or inspect and manage graph lifecycles before creating one.

## 5. Running an Algorithm and Mapping Results to a DTO

`stream` mode returns result records to the client. For PageRank, each record contains `nodeId` and `score`.

~~~java
import java.util.Collection;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Component;

@Component
public class PageRankReader {

    private final Neo4jClient client;

    public PageRankReader(Neo4jClient client) {
        this.client = client;
    }

    public Collection<PageRankResult> streamPageRank(
            String graphName,
            int maxIterations,
            double dampingFactor
    ) {
        return client.query("""
                CALL gds.pageRank.stream($graphName, {
                    maxIterations: $maxIterations,
                    dampingFactor: $dampingFactor
                })
                YIELD nodeId, score
                RETURN gds.util.asNode(nodeId).personId AS personId,
                       score
                ORDER BY score DESC
                """)
            .bind(graphName).to("graphName")
            .bind(maxIterations).to("maxIterations")
            .bind(dampingFactor).to("dampingFactor")
            .fetchAs(PageRankResult.class)
            .mappedBy((typeSystem, record) ->
                new PageRankResult(
                    record.get("personId").asString(),
                    record.get("score").asDouble()
                )
            )
            .all();
    }
}
~~~

DTO:

~~~java
public record PageRankResult(
    String personId,
    double score
) {
}
~~~

Here:

- GDS runs PageRank on the graph projection named `graphName`.
- `gds.util.asNode(nodeId)` fetches the corresponding database node to read its `personId` property.
- `Neo4jClient` maps each record to `PageRankResult`.
- The returned result is specialized read data; `PageRankResult` does not need to be declared as a `@Node`.

Return a business ID such as `personId` instead of storing or exposing internal node IDs. Internal IDs are database implementation details and not stable business identifiers for cross-system exchange.

`fetchAs(...).mappedBy(...)` gives the application control over mapping. If you only need simple data, you can use `fetch().all()` to obtain a collection of maps keyed by returned column names.

## 6. Distinguishing Execution Modes

GDS provides standard execution modes for algorithms:

| Mode | Output | Writes to Neo4j Database? | Purpose |
|---|---|---|---|
| `stream` | Result records | No | Returns scores, component IDs, or algorithm values to the application |
| `stats` | Aggregated statistics | No | Inspects distributions and run metrics |
| `mutate` | Run statistics | No | Attaches results to the in-memory graph projection |
| `write` | Statistics and write counters | Yes | Persists result properties to nodes or relationships in the database |

`stream` example:

~~~cypher
CALL gds.pageRank.stream($graphName)
YIELD nodeId, score
RETURN gds.util.asNode(nodeId).personId AS personId, score
ORDER BY score DESC
~~~

`stats` example:

~~~cypher
CALL gds.pageRank.stats($graphName)
YIELD ranIterations, didConverge
RETURN ranIterations, didConverge
~~~

`mutate` example:

~~~cypher
CALL gds.pageRank.mutate($graphName, {
    mutateProperty: 'pageRank'
})
YIELD nodePropertiesWritten, ranIterations
RETURN nodePropertiesWritten, ranIterations
~~~

`write` example:

~~~cypher
CALL gds.pageRank.write($graphName, {
    writeProperty: 'pageRank'
})
YIELD nodePropertiesWritten, ranIterations
RETURN nodePropertiesWritten, ranIterations
~~~

Distinguish them clearly:

- `mutate` adds properties to the graph currently in the GDS Graph Catalog. These properties are not yet written to database nodes.
- `write` writes result properties back to the graph database. This is a durable data change and must be managed as a write operation.
- `stream` fits cases where the application sends scores into an API response, leaderboard, or another computation step.
- `stats` fits cases where only summary statistics are needed without downloading per-node results.

Do not run `mutate` and assume a repository can read that property from entities in the database. If SDN needs to read the property after the algorithm runs, use `write` or persist the results yourself through another write path.

## 7. Managing Graph Projection Lifecycles

Graph projections consume memory on the Neo4j server. When a graph is no longer needed, release it with `gds.graph.drop`.

~~~cypher
CALL gds.graph.drop($graphName, false)
YIELD graphName
RETURN graphName
~~~

The `false` parameter instructs GDS not to raise an error if the graph no longer exists. This is useful in cleanup steps.

A service can combine projecting, running the algorithm, and dropping:

~~~java
import java.util.Collection;
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class PeopleAnalyticsService {

    private final PeopleGraphProjector projector;
    private final PageRankReader pageRankReader;
    private final GraphCatalogWriter graphCatalogWriter;

    public PeopleAnalyticsService(
            PeopleGraphProjector projector,
            PageRankReader pageRankReader,
            GraphCatalogWriter graphCatalogWriter
    ) {
        this.projector = projector;
        this.pageRankReader = pageRankReader;
        this.graphCatalogWriter = graphCatalogWriter;
    }

    public Collection<PageRankResult> calculatePageRank() {
        String graphName = "people-" + UUID.randomUUID();
        try {
            projector.projectPeople(graphName);
            return pageRankReader.streamPageRank(
                graphName,
                20,
                0.85
            );
        } finally {
            graphCatalogWriter.dropIfExists(graphName);
        }
    }
}
~~~

`GraphCatalogWriter` can use `Neo4jClient` to invoke `gds.graph.drop`:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Component;

@Component
public class GraphCatalogWriter {

    private final Neo4jClient client;

    public GraphCatalogWriter(Neo4jClient client) {
        this.client = client;
    }

    public void dropIfExists(String graphName) {
        client.query("""
                CALL gds.graph.drop($graphName, false)
                YIELD graphName
                RETURN graphName
                """)
            .bind(graphName).to("graphName")
            .run();
    }
}
~~~

Lifecycle guidelines:

- Use unique graph names so concurrent requests do not collide on the same projection.
- Drop only graphs owned by the current workflow.
- Place cleanup in `finally` so it runs even if the algorithm or result mapping throws an error.
- Log cleanup failures; in production, avoid letting a cleanup error mask the original exception that caused the algorithm to fail.
- Monitor the graph catalog and memory if the application retains projections for reuse.
- Never leave temporary graph projections lingering indefinitely after a request finishes.

If a graph must be reused across multiple algorithms, you can retain the projection for a controlled duration instead of re-projecting for every algorithm. In that case, define expiration policies, cleanup routines, and synchronization when source data changes.

## 8. Repository @Query or Neo4jClient?

Procedures can be called via repository `@Query` methods, though GDS outputs are usually specialized DTOs rather than `@Node` aggregates. When a query needs many bound parameters, custom record mapping, or coordination across multiple procedures, `Neo4jClient` is usually easier to read and control.

| Call Method | Best When | Notes |
|---|---|---|
| Repository `@Query` | Short procedure query whose output maps cleanly to a projection/DTO | Keeps query near repository and verify result contract |
| `Neo4jClient` | Parameter binding, custom mapping, multi-step procedures, or Spring transactions needed | Often the best fit for the GDS integration layer |
| Direct Neo4j Java Driver | Low-level API, custom session config, or driver-specific features needed | A standalone session does not automatically join an active Spring transaction |

Example repository query calling a stream procedure:

~~~java
import java.util.Collection;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

@Node("Person")
public record Person(@Id String personId, String name) {
}

public interface PersonAnalyticsRepository
        extends Repository<Person, String> {

    @Query("""
        CALL gds.pageRank.stream($graphName)
        YIELD nodeId, score
        RETURN gds.util.asNode(nodeId).personId AS personId,
               score
        ORDER BY score DESC
        """)
    Collection<PageRankProjection> findPageRank(
        @Param("graphName") String graphName
    );
}
~~~

Projection:

~~~java
public interface PageRankProjection {
    String getPersonId();
    Double getScore();
}
~~~

This example assumes the `graphName` projection has already been created. The repository method only executes the algorithm and maps records; it does not create or drop the graph projection itself.

For more specialized queries, `Neo4jClient` provides explicit mapping via `fetchAs(...).mappedBy(...)`.

If using the Java Driver directly in an SDN application, pay attention to transaction boundaries. Calling `Driver.session()` creates a separate session; it does not automatically join a Spring transaction just because the calling method has `@Transactional`. If you want GDS queries to join the managed transaction, prefer `Neo4jClient` configured with SDN's transaction infrastructure or use SDN's delegated Driver interaction mechanisms.

## 9. GDS and Spring Transactions

`Neo4jClient` integrates with Spring's transaction management. If a service method has `@Transactional`, queries executed through the client can join the active transaction when sharing the same Driver and transaction manager.

However, distinguish two types of state:

1. **Graph data in the database:** nodes, relationships, and properties written by Cypher or GDS `write`.
2. **Graph projections in the GDS Graph Catalog:** in-memory graphs created by `gds.graph.project`.

A projection is an in-memory GDS resource with its own lifecycle. Do not rely on Spring transaction rollback to release a projection automatically. Manage it explicitly with `gds.graph.drop` and proper cleanup.

For `write` operations, the algorithm updates properties on nodes or relationships in the database. Treat this as a write operation and define transaction boundaries, update privileges, and impact on application data.

Avoid wrapping a long-running GDS workflow inside a lengthy business transaction unnecessarily. An analytics pipeline can be split into steps:

- Create projection.
- Run algorithm.
- Save results.
- Drop projection.

Each step needs appropriate error handling and cleanup policies. If business requirements demand that all database changes commit or roll back together, identify clearly which parts belong inside the transaction; the graph projection still requires its own lifecycle management.

## 10. GDS Data and the SDN Entity Model

SDN maps entities according to the domain model; GDS projects graphs according to algorithm needs. The two models can differ.

For example, the domain may have:

~~~text
Person
  - id
  - personId
  - name
  - email
  - status
  - createdAt

KNOWS
  - since
  - source
~~~

The PageRank algorithm might only need:

- Node label `Person`.
- Relationship type `KNOWS`.
- Property `personId` to link results back to the domain.
- Optionally a weight property if the algorithm uses weights.

There is no need to project every property of an entity. Larger projections consume more memory and increase processing overhead.

Keep result types separated:

| Data Type | Purpose |
|---|---|
| `Person` entity | Reading/writing business data via SDN |
| `PageRankResult` DTO | Returning algorithm scores |
| `GraphProjectionSummary` DTO | Returning node count, relationship count, and projection name |
| `CommunityResult` DTO | Returning community IDs or detected groups |

Do not turn every algorithm result into an entity just to use a repository. Outputs like scores, ranks, component IDs, or similarity values usually belong in DTOs, projection interfaces, or dedicated read models.

If GDS `write` persists a `pageRank` property onto `Person`, decide intentionally whether to include that property on the entity. Only add the field to the entity if it is genuinely part of the application model and has clear update rules.

## 11. Optimizing Projections and Algorithms

Graph projections and algorithms can consume substantial memory. Before running on large graphs:

- Select only the necessary labels and relationships.
- Project only node/relationship properties used by the algorithm.
- For native projections, check property type restrictions supported by your GDS version; convert or encode unsupported properties into allowed types before projecting.
- Use `estimate` procedures when appropriate to estimate memory usage.
- Choose an execution mode suited to result size.
- Limit returned rows if only top-N is needed.
- Avoid streaming millions of records to the application when `write`, `mutate`, or `stats` can be used.
- Monitor the graph catalog to catch projections outliving their expected lifespan.

Example limiting to the top 20 results:

~~~cypher
CALL gds.pageRank.stream($graphName)
YIELD nodeId, score
RETURN gds.util.asNode(nodeId).personId AS personId,
       score
ORDER BY score DESC
LIMIT $limit
~~~

`LIMIT` reduces the number of records sent over the network to the application. However, the algorithm may still have to compute scores across the entire graph before sorting and limiting results.

When an algorithm needs a weight property, project that property with the right type and check for null or missing values before running. Never assume every relationship has a weight property.

## 12. Access Privileges and Safety When Calling Procedures

GDS procedures run with the privileges of the connected account and can read or write large amounts of data. Apply these principles:

- Grant only the required procedure execution privileges.
- Separate privileges for running `stream` algorithms from privileges for using `write` mode if architecture permits.
- Control which target databases and graph types may be projected.
- Bind all input values such as graph name, iteration count, damping factor, and limit.
- Never concatenate user parameters into procedure names or Cypher strings.
- Check resource limits and user permissions before executing heavy workloads.
- Log runtime, graph name, projection size, and summary counters.

Procedure names are application-defined query syntax, not arbitrary bound parameters. If an algorithm is selected per request, use an allowlist mapping the business selection to one of a fixed set of predefined queries.

For GDS `write`, specify which properties may be written and whether other applications depend on those properties. Never allow an analytics job to overwrite a business property of the same name.

## 13. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Procedure does not exist | GDS not installed or version does not support the procedure | Check GDS installation and version |
| Not permitted to call `gds.*` | Account lacks procedure privileges | Grant minimum required privileges |
| Projection creation fails | Graph name already exists or invalid projection | Use unique names and verify labels/relationships |
| Algorithm reports missing property | Projection omitted the required property | Add the property to the projection |
| `Neo4jClient` fails to map result | Column names or data types differ from expected DTO | Check `YIELD`/`RETURN` and mapping function |
| Property not visible after `mutate` | `mutate` only modifies the in-memory GDS graph | Use `write` if persistence to the database is needed |
| Graph Catalog keeps growing | Temporary projections not dropped | Clean up with `gds.graph.drop` |
| Two requests overwrite a graph projection | Reusing the same graph name | Generate unique names or synchronize lifecycle |
| Reading nodes by unstable internal ID | Exposing `nodeId` in APIs as a business ID | Return a business identifier property |
| GDS query does not join Spring transaction | Using an independent Driver session | Use `Neo4jClient` or appropriate transaction integration |
| Algorithm triggers DB out-of-memory | Projection/algorithm too large | Estimate memory, narrow projection, and control concurrency |
| `write` alters unintended data | Confusing `stream`/`mutate`/`write` modes | Choose mode and target property explicitly |

## 14. Testing the GDS Integration Layer

Unit tests can verify record-to-DTO mappers using sample data. However, only integration tests against a Neo4j instance with a compatible GDS installation verify that procedures, execution privileges, graph projections, and algorithm outputs work in a real environment.

Test at least these scenarios:

1. Call `gds.version()` or list procedures to confirm GDS is ready.
2. Project a small graph and verify node and relationship counts.
3. Run `stream` and verify results map cleanly into DTOs.
4. Verify `stream` and `stats` do not write properties onto source nodes.
5. Run `mutate` and verify the property exists only in the projection before dropping.
6. Run `write` and verify the result property appears in the database.
7. Invoke cleanup both when the algorithm succeeds and when it throws an error.
8. Run two concurrent workflows to confirm graph names do not conflict.

The test environment must have the right GDS library installed. A standard Neo4j test server does not automatically include GDS just because tests use SDN or Testcontainers. If a CI pipeline cannot provide GDS, separate mapping unit tests from integration tests running against a Neo4j environment with the plugin installed.

## 15. Hands-on Exercise

Suppose an application manages a `Person` network with `KNOWS` relationships. Each `Person` has `personId` and `name`; each relationship may have a `strength` property.

Complete the following:

1. Verify the Neo4j server has GDS installed and the account has permission to call procedures.
2. Create a graph projection containing only `Person` and `KNOWS`.
3. Read `graphName`, `nodeCount`, and `relationshipCount` from the projection result.
4. Run `gds.pageRank.stream` via `Neo4jClient`.
5. Map `personId` and `score` into `PageRankResult`.
6. Return the top 10 `Person` nodes by score.
7. Run `gds.pageRank.stats` and compare the summary metrics.
8. Run `gds.pageRank.mutate` and confirm the property exists only in the graph projection.
9. Run `gds.pageRank.write` and confirm the property is written back to `Person` in the database.
10. Drop the projection inside `finally`, even when the computation step fails.
11. Write an integration test verifying `stream` does not modify nodes.
12. Write an integration test verifying `write` mode creates the result property.
13. Test two concurrent requests with distinct graph names.
14. Measure memory and runtime when projecting the full graph versus a scoped projection.

Self-check questions:

- Is GDS a library running in the Java application or on the Neo4j server?
- Why can `Neo4jClient` invoke GDS without a dedicated algorithm API in SDN?
- How does a graph projection differ from a `@Node` entity?
- How do `stream`, `stats`, `mutate`, and `write` differ?
- Why does `mutate` not make properties appear in the database?
- When should you use repository `@Query` vs. `Neo4jClient`?
- Why should internal node IDs not be used as API identifiers?
- Why must projections be dropped after completion?
- Does a direct Driver session automatically join a Spring transaction?
- What factors affect memory consumption when running GDS?

## Conclusion

Neo4j Graph Data Science provides graph algorithms as Cypher procedures running on the Neo4j server. Spring Data Neo4j does not implement these algorithms; applications use `Neo4jClient`, repository `@Query`, or the Java Driver to invoke procedures. For workflows requiring parameter binding and specialized result mapping, `Neo4jClient` is typically the clearest integration point because it works with Spring transaction management.

Keep in-memory graph projections distinct from SDN-managed entities. Choose `stream` when retrieving results, `stats` when inspecting statistics, `mutate` when updating a projection, and `write` when persisting result properties to the database. Explicitly manage graph names, memory, procedure privileges, and cleanup; use DTOs for algorithm results and business IDs to link results back to the domain model.

## References

- [Neo4j Graph Data Science: Getting started](https://neo4j.com/docs/graph-data-science/current/getting-started/)
- [Neo4j Graph Data Science: Running algorithms](https://neo4j.com/docs/graph-data-science/current/common-usage/running-algos/)
- [Neo4j Graph Data Science: Graph Catalog operations](https://neo4j.com/docs/graph-data-science/current/operations-reference/graph-operation-references/)
- [Neo4j Graph Data Science: Creating graphs and projections](https://neo4j.com/docs/graph-data-science/current/management-ops/graph-creation/)
- [Neo4j Graph Data Science: Native projection, property selection and lifecycle](https://neo4j.com/docs/graph-data-science/current/management-ops/graph-creation/graph-project/)
- [Spring Data Neo4j: Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Spring Data Neo4j FAQ: Custom queries and custom mappings](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j API: Neo4jClient.MappingSpec](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jClient.MappingSpec.html)
