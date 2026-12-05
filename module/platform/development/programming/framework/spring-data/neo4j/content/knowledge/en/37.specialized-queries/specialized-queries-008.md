# Mapping Algorithm Results to DTOs Instead of Persistence Entities

Specialized queries often return values computed on the fly while reading the graph: PageRank scores, similarity scores, neighbor counts, rankings, distances, or paths. These values describe the outcome of a computation, not necessarily durable properties of nodes or relationships. In Spring Data Neo4j (SDN), map them to read-oriented DTOs instead of forcing every result into `@Node` persistence entities.

DTOs represent the exact shape a use case needs, limit the fields returned, and keep partially hydrated objects out of write flows. With Neo4j Graph Data Science (GDS) algorithms, `stream` mode returns result rows that can be mapped directly into DTOs using `Neo4jClient.fetchAs(...).mappedBy(...)`.

## 1. Algorithm Results Are Not Equivalent to Entities

A `@Node` entity models data with identity and a lifecycle in the graph. For example, `Person` has `personId`, `name`, and relationships such as `FOLLOWS`. A PageRank algorithm result, by contrast, might only contain `personId`, `name`, and `score`.

The two data types serve different purposes:

| Data | Purpose | Suitable Java Type |
|---|---|---|
| `Person` stored in the graph | Represents a node and mapped relationships | `@Node` entity |
| Query-time PageRank score | Displays rankings or sorts results | `PersonRankDto` |
| Similarity score between two people | Displays connection recommendations | `SimilarityDto` |
| Shortest path between two points | Displays route and total cost | `PathResultDto` |
| Node counts, edge counts, or percentiles | Displays summary reports | Statistics DTO |

When results are only used for API responses, display, or further application-layer computation, a DTO is the natural read model. DTOs do not need `@Node`, `@Id`, or `@Relationship`, and should never be passed to a repository's `save()` method.

### Why Not Hydrate and Return the Entity?

An entity hydrated by SDN from a custom query may contain only a subset of properties or relationships. If the application later modifies and saves that entity, SDN can treat the unhydrated portions of the graph as absent and unintentionally delete or overwrite relationships.

Algorithm results may also include non-graph fields such as `score`, `rank`, `similarity`, or `totalCost`. Adding those fields to an entity merely to receive query output mixes transient computed values into the persistence model.

Keep a clear boundary:

- Entities represent graph data to be read and written.
- DTOs represent query or algorithm outputs tailored to a specific use case.
- Mappers transform Neo4j records into DTOs.
- If an algorithm result needs long-term persistence, explicitly write it as a property or relationship through a proper workflow and read it back under the designed model.

## 2. Choosing the Right GDS Execution Mode

Neo4j Graph Data Science offers different execution modes. Choose the mode before designing your DTO:

| Mode | Output | Writes Data? | Common Use Case |
|---|---|---|---|
| `stream` | Algorithm result rows | Does not write to graph | Returning scores, ranks, or paths as DTOs |
| `stats` | Single summary statistics row | No | Retrieving counts and result distributions |
| `mutate` | Statistics; results added to in-memory graph | Does not write to database | Reusing algorithm outputs in subsequent steps on the same projected graph |
| `write` | Statistics; results written back to Neo4j | Yes | Persisting scores or relationships for many downstream queries |

When mapping results to DTOs without altering the graph, `stream` is usually the right choice. For example, PageRank stream returns `nodeId` and `score`; Cypher can enrich them with needed properties and return a flat record.

If the application needs to read scores repeatedly without re-running the algorithm on every request, consider `write` to persist scores onto node properties. At that point, the result becomes graph data queryable under the persistence model. `mutate` only modifies the in-memory projected graph; it does not automatically persist results to the database.

GDS is a library/procedure package that must be installed and configured on Neo4j. The examples below assume the `socialGraph` projection already exists and contains `Person` nodes with a stable `personId` property and `name`.

## 3. Using GDS Stream and Returning Meaningful Business Scalars

PageRank returns `nodeId` and `score`. `nodeId` is Neo4j's internal node identifier, not a business key suitable for long-term storage or APIs/DTOs. Use `gds.util.asNode(nodeId)` to fetch the corresponding node, then return `personId` and the needed fields.

```cypher
CALL gds.pageRank.stream($graphName)
YIELD nodeId, score
WITH gds.util.asNode(nodeId) AS person, score
WHERE person IS NOT NULL
  AND person.personId IS NOT NULL
RETURN person.personId AS personId,
       person.name AS name,
       score AS score
ORDER BY score DESC, personId ASC
LIMIT $limit;
```

The query performs these steps:

1. Calls the PageRank algorithm in `stream` mode on the projected graph.
2. Receives `nodeId` and `score` from GDS.
3. Resolves `nodeId` to a node using `gds.util.asNode()`.
4. Filters out records where the node no longer exists or lacks a business ID.
5. Returns only the three columns needed for the read model.
6. Sorts deterministically by descending `score` and ascending `personId`.
7. Limits results in the database with `$limit`.

The aliases in `RETURN` form the contract between Cypher and the Java mapper. If `personId` changes to `id`, the mapper must be updated to match.

### Why Not Return nodeId Directly?

Internal node IDs only have meaning inside the database and for the lifetime of that node. When nodes are deleted or databases change, internal IDs should never serve as business keys in DTOs, URLs, or cross-system integration payloads. Returning `personId` gives consumers a stable domain identifier.

`gds.util.asNode()` can return `null` if the corresponding node no longer exists in the database. `WHERE person IS NOT NULL` guards subsequent property accesses. If the algorithm runs on an older graph projection, account for when the projection was created and your graph refresh policy.

## 4. Designing a Dedicated DTO for Algorithm Results

The DTO contains only the fields required by the use case:

```java
public record PersonRankDto(
        String personId,
        String name,
        double score) {
}
```

This is a read model:

- No `@Node`, because it does not represent a persisted node.
- No `@Id`, because the DTO's fields are merely result values.
- No relationship collections, because the query only returns scores and identifying metadata.
- No need to pull every property of `Person` into the DTO.

If the API needs a rank number, you can add `rank` using Cypher or compute it in the application layer once a deterministic ordering is established. If only returning the top N, apply `ORDER BY` and `LIMIT` directly in Cypher to reduce records transferred over Bolt.

## 5. Mapping with Neo4jClient.fetchAs(...).mappedBy(...)

`Neo4jClient` is well suited for custom queries whose outputs are not domain entities. The `fetchAs(Target.class).mappedBy(...)` API lets you read each `Record` and construct the DTO directly. `Neo4jClient` still participates in Spring transaction management while providing parameter binding and access to the Neo4j type system in the mapper.

```java
import java.util.Collection;

import org.neo4j.driver.Value;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class PersonRankingReader {

    private static final String TOP_RANKED_PEOPLE = """
            CALL gds.pageRank.stream($graphName)
            YIELD nodeId, score
            WITH gds.util.asNode(nodeId) AS person, score
            WHERE person IS NOT NULL
              AND person.personId IS NOT NULL
            RETURN person.personId AS personId,
                   person.name AS name,
                   score AS score
            ORDER BY score DESC, personId ASC
            LIMIT $limit
            """;

    private final Neo4jClient neo4jClient;

    public PersonRankingReader(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional(readOnly = true)
    public Collection<PersonRankDto> topRanked(String graphName, int limit) {
        if (graphName == null || graphName.isBlank()) {
            throw new IllegalArgumentException("graphName is required");
        }
        if (limit <= 0) {
            throw new IllegalArgumentException("limit must be positive");
        }

        return neo4jClient.query(TOP_RANKED_PEOPLE)
                .bind(graphName).to("graphName")
                .bind(limit).to("limit")
                .fetchAs(PersonRankDto.class)
                .mappedBy((typeSystem, record) -> {
                    Value nameValue = record.get("name");
                    String name = nameValue.isNull()
                            ? null
                            : nameValue.asString();

                    return new PersonRankDto(
                            record.get("personId").asString(),
                            name,
                            record.get("score").asDouble());
                })
                .all();
    }
}
```

`typeSystem` is passed to the mapper when specialized Neo4j type conversions are needed. This example only reads scalars, so it does not use that parameter. `Value.isNull()` is checked before calling `asString()` to handle cases where `name` is absent.

Points to keep consistent:

- Parameter names in the query and `.bind(...).to(...)` must match.
- The aliases `personId`, `name`, and `score` must match the keys read from `Record`.
- Returned Cypher types must match calls like `asString()` or `asDouble()`.
- Check for null before converting optional fields.
- Use `all()` when a collection is genuinely needed; for large result sets, limit or paginate before materializing.

## 6. When to Use Repository DTO Projections Directly?

SDN supports DTO-based projections for repository queries. This is convenient when a custom query returns a domain node together with a few extra computed properties.

Suppose a repository manages the `Person` entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personId;

    private String name;
}
```

A DTO projection has the entity's fields plus `score`:

```java
public class PersonRankView {

    private String personId;
    private String name;
    private Double score;

    protected PersonRankView() {
    }

    public String getPersonId() { return personId; }
    public String getName() { return name; }
    public Double getScore() { return score; }

    public void setPersonId(String personId) { this.personId = personId; }
    public void setName(String name) { this.name = name; }
    public void setScore(Double score) { this.score = score; }
}
```

The repository can return the projection:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        CALL gds.pageRank.stream($graphName)
        YIELD nodeId, score
        WITH gds.util.asNode(nodeId) AS person, score
        WHERE person IS NOT NULL
        RETURN person, score AS score
        ORDER BY score DESC
        LIMIT $limit
        """)
    List<PersonRankView> findTopRanked(
            @Param("graphName") String graphName,
            @Param("limit") int limit);
}
```

In a DTO projection, properties of the domain type populate the entity portion of the DTO; extra properties like `score` are populated from the returned record. Extra property/alias names must match exactly. Simple types and persistent entities (as well as collections of them) are supported, whereas `Map` is not a supported extra property type under this projection mechanism.

For purely algorithmic results made of multiple scalars or custom shapes, `Neo4jClient` is usually clearer because the mapper controls each field directly. Repository DTO projections fit when the result remains anchored to a root entity and only adds a few computed fields.

## 7. Choosing Between Repository Projections and Neo4jClient

| Criterion | Repository DTO Projection | `Neo4jClient` Custom Mapping |
|---|---|---|
| Result tied to a root entity | Suitable | Possible, though mapped manually |
| Result consists of standalone algorithm scalars | Constrained by projection rules | Very suitable |
| Need fine-grained per-field conversion control | Less direct | Explicit via `mappedBy` |
| Result has a custom structure | Constrained by projection types | Can construct custom DTOs or collections |
| Query needs fluent parameter binding | Uses `@Query` and `@Param` | Uses `.bind(...).to(...)` |
| Need reusable repository fragment | Can declare projection methods | Can wrap custom fragment using `Neo4jClient` |

Do not create an entity just to have somewhere to hold results. Choose the abstraction based on the result shape and the object's role in the application layer.

## 8. Mapping Other Result Shapes: Scores, Statistics, and ID Lists

Not every algorithm returns one node and one score. Some return node pairs with similarity scores; some return component IDs; some return lists of node IDs along a path.

Example DTO for similarity results:

```java
public record PersonSimilarityDto(
        String sourcePersonId,
        String targetPersonId,
        double similarity) {
}
```

Cypher resolves both internal IDs to nodes and returns business keys:

```cypher
CALL gds.nodeSimilarity.stream($graphName)
YIELD node1, node2, similarity
WITH gds.util.asNode(node1) AS source,
     gds.util.asNode(node2) AS target,
     similarity
WHERE source IS NOT NULL
  AND target IS NOT NULL
RETURN source.personId AS sourcePersonId,
       target.personId AS targetPersonId,
       similarity AS similarity
ORDER BY similarity DESC, sourcePersonId, targetPersonId
LIMIT $limit;
```

When writing the mapper, map each alias to its corresponding field. Do not put entire nodes into the DTO if the UI only needs IDs and scores; avoid sending unnecessary properties over the network.

For algorithms returning lists of node IDs, you can use `gds.util.asNodes(nodeIds)` and extract business IDs into a list in Cypher. Check for nodes that may no longer exist and handle nulls appropriately. For path results, a DTO can hold a `List<String>` of business IDs and total cost rather than storing a full `Path` or graph entity.

## 9. Controlling Result Size and Performance

`stream` outputs can be very large, sometimes on the order of the number of nodes in the projected graph. Avoid calling `all()` on the entire result set if the API only needs the top 20 or a small page.

Guidelines:

1. `RETURN` only the fields needed for the DTO.
2. Use `ORDER BY` and `LIMIT` in Cypher for top-N use cases.
3. Use a stable tiebreaker such as a business ID to keep ordering deterministic when scores tie.
4. Use appropriate pagination/streaming for large results; do not materialize an entire graph on the heap just to serve one API call.
5. Choose an appropriate graph projection and algorithm configuration; DTO mapping does not make the algorithm cheaper if GDS still computes across the whole graph.
6. Measure procedure runtime, record count, payload size, and application heap usage.

`LIMIT` restricts the number of records returned, but does not necessarily make the algorithm compute over only that many nodes. PageRank may still need to run across the entire graph projection before Cypher picks the top N. To reduce computation cost, look at projection scope, algorithm configuration, or persisting results for reuse.

## 10. Never Accidentally Save DTOs or Partially Hydrated Entities

A DTO is a read object. Never pass `PersonRankDto` or `PersonRankView` into `personRepository.save(...)`. It does not represent a complete node, and scores can change every time the algorithm runs.

Likewise, never return a partially hydrated `Person` entity from a custom query and reuse it as a full aggregate for saving. SDN treats entity mapping as the complete data model to synchronize; relationships not hydrated by the query can be affected on save.

If business requirements change and scores must be stored long-term:

1. Choose an explicit target property, such as `pageRankScore`.
2. Run GDS in `write` mode or write results with Cypher keyed by a stable identifier.
3. Track computation timestamps, algorithm versions, and configuration if auditing is required.
4. Read the data back using entities or projections tailored to the usage goal.

Never use `stream` and then automatically save each DTO back to nodes without clearly defining consistency, transactions, result versioning, and re-run behavior.

## 11. Testing DTO Mapping

Tests should verify both the query and the alias/type contract:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Collection;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonRankingReaderTest {

    @Autowired
    PersonRankingReader reader;

    @Test
    void mapsAlgorithmRowsToReadDto() {
        Collection<PersonRankDto> results = reader.topRanked("socialGraph", 10);

        assertThat(results).isNotEmpty();
        assertThat(results).allSatisfy(result -> {
            assertThat(result.personId()).isNotBlank();
            assertThat(result.score()).isGreaterThanOrEqualTo(0.0);
        });
    }
}
```

This is an integration test that requires the `socialGraph` projection and test data to be prepared beforehand. If GDS is unavailable in the test environment, you can unit test the mapper independently with fixture `Record` objects or test the custom query with a Cypher query returning the same aliases and types.

Additional cases to test:

- Missing `personId`: the query filters out the node or the mapper rejects the data.
- Null `name`: the DTO receives `null` per the defined contract.
- Non-numeric `score`: the test must fail to catch a broken result schema.
- Two nodes with equal scores: ordering stays deterministic thanks to the tiebreaker.
- Zero or negative `limit`: the application layer rejects it before sending the query.
- Node in projection no longer in database: `gds.util.asNode()` returns null and the query handles it safely.

## 12. Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Mapping algorithm outputs into `@Node` entities | Mixes computed outputs with the persistence model | Create a dedicated DTO for the read model |
| Using `nodeId` as a business ID | Internal ID is unsuitable for long-term storage or APIs | Resolve to a business key via `gds.util.asNode()` |
| Omitting `gds.util.asNode()` when node properties are needed | DTO only has internal ID and score | Resolve ID to node and return required scalars |
| Cypher aliases differ from mapper keys | Reads wrong fields or fails mapping | Keep aliases and DTO constructors synchronized |
| Calling `asString()` on null values | Runtime conversion error | Check `Value.isNull()` first |
| Using DTO projection without matching alias for extra fields | SDN cannot find data to populate DTO | Return the exact property name in the record |
| Using `Map` as an extra field in a DTO projection | Exceeds projection type limits | Use supported scalars/collections or a `Neo4jClient` mapper |
| Saving a partially hydrated entity | Can delete or overwrite unloaded relationships | Use DTOs for read queries or hydrate fully before writing |
| Calling `all()` over the entire graph | High memory consumption and network transfer | Filter, `ORDER BY`, `LIMIT`, or paginate |
| Assuming `LIMIT` makes PageRank compute only top N nodes | Underestimates algorithm cost | Optimize graph projection and execution mode |
| Using GDS `stream` when scores must be persisted long-term | Must re-run algorithm on every read | Consider `write` and manage the result property |

## 13. Hands-on Exercise

Assume the `socialGraph` graph contains `Person` nodes with `personId` and `name`:

1. Run `gds.pageRank.stream('socialGraph')` and inspect the `nodeId` and `score` columns.
2. Use `gds.util.asNode(nodeId)` to return `personId` and `name` instead of internal IDs.
3. Create `PersonRankDto` as a Java record with no persistence annotations.
4. Use `Neo4jClient.fetchAs(PersonRankDto.class).mappedBy(...)` to map each record.
5. Bind `graphName` and `limit` as named parameters.
6. Test cases where `name` is null and where a `person` no longer exists.
7. Add a tiebreaker to `ORDER BY` for deterministic ordering.
8. Compare with a repository DTO projection when the query returns the root node along with extra scores.
9. Run the same algorithm in `write` mode in a test environment and compare with `stream`; explain when a score should become a node property.
10. Write an integration test verifying the mapper returns the right DTO and never needs `save()` for read results.

After the exercise, explain why algorithm outputs are read models, how `nodeId` is mapped to a business ID, the differences between repository DTO projections and `Neo4jClient`, and when to use GDS `stream` versus `write`.

## Conclusion

Algorithm outputs such as PageRank, similarity, or shortest paths are typically data serving a read use case rather than entities meant to be saved. Use GDS `stream` to return result rows, translate internal node IDs into business IDs in Cypher, and map results to DTOs using `Neo4jClient.fetchAs(...).mappedBy(...)`. Use repository DTO projections when results remain tied to a root entity and only add computed fields. Keep DTOs separate from persistence entities, control aliases and data types, limit results directly in Cypher, and write scores back to the graph only when the business genuinely requires persistence.

## References

- [Spring Data Neo4j – Custom queries and custom mappings](https://docs.spring.io/spring-data/neo4j/reference/faq.html#custom-queries)
- [Spring Data Neo4j – Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Neo4j Graph Data Science – Running algorithms](https://neo4j.com/docs/graph-data-science/current/common-usage/running-algos/)
- [Neo4j Graph Data Science – Utility functions](https://neo4j.com/docs/graph-data-science/current/management-ops/utility-functions/)
- [Neo4j Graph Data Science – PageRank](https://neo4j.com/docs/graph-data-science/current/algorithms/page-rank/)
