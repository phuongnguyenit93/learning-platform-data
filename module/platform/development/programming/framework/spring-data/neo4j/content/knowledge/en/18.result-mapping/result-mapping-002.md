# Requiring One Record to Contain Enough Data for One Root Entity

This lesson belongs to the **Result Mapping** chapter of the **SPRING_DATA_NEO4J** module. When writing a custom query with `@Query`, Spring Data Neo4j does not only need to know which node is the result. The framework also needs the related relationships and nodes to construct the entity graph according to its metadata. Because SDN processes results record by record, the shape of the result set determines whether the mapped graph is complete.

The key rule is: **each root entity must be represented by a single record containing enough data for that entity and the relationships to be hydrated**. If a query returns multiple records repeating the same root node, with each record carrying only a subset of its relationships, SDN does not automatically merge those records into a single complete entity graph. For one-to-many relationships, you typically need `collect()` to gather the relationships and the nodes at the other end into the same record.

## 1. Root Entity and Result Record

Suppose the model has one movie and multiple actors. The `ACTED_IN` relationship goes from `Person` to `Movie`:

```text
(Person:An)-[:ACTED_IN {roles: ['Neo']}]->(Movie:The Matrix)
(Person:Bình)-[:ACTED_IN {roles: ['Trinity']}]->(Movie:The Matrix)
(Person:Chi)-[:ACTED_IN {roles: ['Morpheus']}]->(Movie:The Matrix)
```

When querying the movie `The Matrix`, `Movie` is the **root entity** to be mapped. The `Person` nodes and `ACTED_IN` relationships are the related data used to populate the `Movie` graph.

Simplified entity example:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Relationship.Direction;

@Node("Movie")
public class Movie {

    @Id
    private String title;

    @Relationship(type = "ACTED_IN", direction = Direction.INCOMING)
    private List<ActorCredit> cast = new ArrayList<>();
}
```

The relationship properties class holds the edge data and the actor node at the other end:

```java
import java.util.List;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class ActorCredit {

    @RelationshipId
    private Long id;

    private List<String> roles;

    @TargetNode
    private Person actor;
}
```

Because `ACTED_IN` is an `INCOMING` relationship relative to `Movie`, `@TargetNode` in `ActorCredit` points to the `Person` at the source end of the relationship. One `Movie` can have multiple `ActorCredit` elements in `cast`.

## 2. The Problem When Each Relationship Produces One Record

The following simple query finds a movie and each actor:

```cypher
MATCH (m:Movie {title: $title})<-[r:ACTED_IN]-(p:Person)
RETURN m, r, p;
```

If the movie has three actors, the result set may contain three records:

| Record | `m` | `r` | `p` |
|---|---|---|---|
| 1 | The Matrix | ACTED_IN / Neo | An |
| 2 | The Matrix | ACTED_IN / Trinity | Bình |
| 3 | The Matrix | ACTED_IN / Morpheus | Chi |

Node `m` repeats across all three records. Each record contains only one relationship and one related node. Because SDN processes record by record, the framework cannot by default merge these three partial results into a single `Movie` with all three `cast` elements. If mapped to a list, duplicate roots may appear or the graph may only be partially hydrated.

This is a result-shape problem, not caused by using `List<ActorCredit>` or `Set<ActorCredit>` in the entity. Changing the Java collection type does not solve a root node being repeated across multiple records.

## 3. Using collect() to Produce One Record per Root

Gather the relationships and related nodes using `collect()`:

```cypher
MATCH (m:Movie {title: $title})<-[r:ACTED_IN]-(p:Person)
RETURN m, collect(r) AS actingRelationships, collect(p) AS actors;
```

Instead of three records, the query returns one record:

| `m` | `actingRelationships` | `actors` |
|---|---|---|
| The Matrix | `[r1, r2, r3]` | `[An, Bình, Chi]` |

One record now contains the root node along with the set of relationships and target nodes needed for SDN to build the `cast` collection. `collect(r)` preserves the relationships, including the `roles` property; `collect(p)` provides the nodes at the other end. When mapping relationship properties, you must return both the relationships and the related nodes, not just the root node.

### Mapping via a Repository

Example repository returning a `Movie` with its cast:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface MovieRepository extends Neo4jRepository<Movie, String> {

    @Query("""
        MATCH (m:Movie {title: $title})<-[r:ACTED_IN]-(p:Person)
        RETURN m, collect(r), collect(p)
        """)
    Optional<Movie> findWithCastByTitle(@Param("title") String title);
}
```

`Optional.empty()` indicates the movie was not found. When a result exists, the record contains `m`, the list of relationships, and the list of related nodes so SDN can map them into `Movie` along with `cast`.

## 4. Preserving the Root When There Are No Relationships

A query using `MATCH` requires finding the relationship. If a movie does not yet have any actors, the entire result may disappear even though the `Movie` node exists.

Use `OPTIONAL MATCH` if you need to return the root even when no relationships exist:

```cypher
MATCH (m:Movie {title: $title})
OPTIONAL MATCH (m)<-[r:ACTED_IN]-(p:Person)
RETURN m, collect(r) AS actingRelationships, collect(p) AS actors;
```

`OPTIONAL MATCH` keeps `m` when there are no actors. In that case, null values from the unmatched branch are ignored by `collect()`, producing empty collections. The result still contains one record for the movie and two empty collections.

Distinguish between two cases:

- `Movie` not found: no records returned, and the repository returns `Optional.empty()`.
- `Movie` found, but no `ACTED_IN` relationships: one record returned, with empty `collect(r)` and `collect(p)`.

## 5. One Record per Root When Querying Multiple Roots

This rule does not mean the entire query may return only a single record. If a query needs to return multiple movies, produce one record per movie. Cypher groups results by the non-aggregating expressions in `RETURN`; when returning node `m` together with `collect()` expressions, each `m` becomes a group:

```cypher
MATCH (m:Movie)
OPTIONAL MATCH (m)<-[r:ACTED_IN]-(p:Person)
RETURN m, collect(r) AS actingRelationships, collect(p) AS actors;
```

If 20 movies match, the result can have 20 records, each representing one `Movie` and containing the complete set of `ACTED_IN` relationships for that movie. What must be avoided is multiple records for the same root.

Keep the root node in `RETURN` so SDN recognizes the entity to hydrate. Avoid adding non-aggregating values that vary per relationship to `RETURN`, as they can split one root into multiple groups. If you need to display extra scalars per relationship, consider placing them in a separate projection or collecting them into a corresponding collection.

## 6. Avoiding Cartesian Products with Multiple Relationship Branches

A root may have multiple relationship types—for instance, a movie with both actors and directors. If you chain two independent branches in the same query:

```cypher
MATCH (m:Movie {title: $title})<-[acted:ACTED_IN]-(actor:Person)
MATCH (m)<-[directed:DIRECTED]-(director:Person)
RETURN m,
       collect(acted), collect(actor),
       collect(directed), collect(director);
```

Suppose a movie has 5 actors and 2 directors. The two branches can produce 5 × 2 = 10 intermediate rows. As a result, each actor relationship is repeated by the number of directors, and each director relationship is repeated by the number of actors. Simply adding `collect()` at the end can retain duplicates in the collections.

You can use `collect(DISTINCT ...)` to remove duplicates, but the query still builds a Cartesian product of intermediate rows. A cleaner approach is to collect each independent branch inside a correlated subquery:

```cypher
MATCH (m:Movie {title: $title})
CALL {
    WITH m
    OPTIONAL MATCH (m)<-[r:ACTED_IN]-(actor:Person)
    RETURN collect(r) AS actingRelationships,
           collect(actor) AS actors
}
CALL {
    WITH m
    OPTIONAL MATCH (m)<-[r:DIRECTED]-(director:Person)
    RETURN collect(r) AS directingRelationships,
           collect(director) AS directors
}
RETURN m,
       actingRelationships, actors,
       directingRelationships, directors;
```

Each subquery receives the root `m`, processes a single relationship type, and returns the collected lists. Because each branch is aggregated separately, the number of actors is not multiplied by the number of directors. The final record contains one `Movie` along with the collections from each branch.

When using `CALL { ... }` syntax, ensure your Neo4j version supports the subquery syntax used. For simple queries with only one relationship branch, `OPTIONAL MATCH` combined with `collect()` is usually sufficient.

## 7. Relationship Properties Require Both the Edge and the Other Node

If an entity uses `@RelationshipProperties`, the collection does not contain only target nodes. It also holds data located on the edge. For example:

```text
(Person:An)-[:ACTED_IN {roles: ['Neo']}]->(Movie:The Matrix)
```

To map `ActorCredit`, the query must provide:

- `m`: the root `Movie` node.
- `r`: the `ACTED_IN` relationship with the `roles` property.
- `p`: the `Person` node at the other end.

Example:

```cypher
MATCH (m:Movie {title: $title})<-[r:ACTED_IN]-(p:Person)
RETURN m, collect(r), collect(p);
```

Returning only `m` and `collect(p)` will not provide the relationship objects along with the edge properties. Returning only `m` and `collect(r)` also does not provide enough related node data to fully hydrate `@TargetNode`. Return both corresponding sets of data.

## 8. Mapping Graphs Deeper Than One Level

The previous example only loads a movie's actors. However, if each actor also has other movies, the graph to hydrate may be deeper:

```text
(The Matrix)<-[:ACTED_IN]-(An)-[:ACTED_IN]->(John Wick)
             <-[:ACTED_IN]-(Bình)-[:ACTED_IN]->(Speed)
```

A path-based query can traverse multiple hops:

```cypher
MATCH path = (m:Movie {title: $title})
             <-[:ACTED_IN]-(:Person)
             -[:ACTED_IN*0..]->(:Movie)
RETURN path;
```

However, Spring Data Neo4j does not directly map `PATH` values into an entity graph in the usual way. You must extract nodes and relationships from the path and include them in the record.

### Collecting Paths and Letting SDN Flatten on the Client Side

```cypher
MATCH path = (m:Movie {title: $title})
             <-[:ACTED_IN]-(:Person)
             -[:ACTED_IN*0..]->(:Movie)
RETURN m,
       collect(nodes(path)) AS pathNodes,
       collect(relationships(path)) AS pathRelationships;
```

`collect(nodes(path))` and `collect(relationships(path))` produce nested list structures, such as `[[node1, node2], [node1, node3]]`. Spring Data Neo4j supports flattening nested lists of nodes and relationships during mapping. This turns a set of paths into a single record containing the root and the required nodes and relationships.

### Reducing Paths on the Database Side

If you want to deduplicate before returning results, you can collect the paths and use `reduce()` to build lists of unique nodes and relationships:

```cypher
MATCH path = (m:Movie {title: $title})
             <-[:ACTED_IN]-(:Person)
             -[:ACTED_IN*0..]->(:Movie)
WITH m, collect(path) AS paths
WITH m,
     reduce(allNodes = [], p IN paths |
         reduce(acc = allNodes, n IN nodes(p) |
             CASE WHEN n IN acc THEN acc ELSE acc + n END
         )
     ) AS uniqueNodes,
     reduce(allRels = [], p IN paths |
         reduce(acc = allRels, r IN relationships(p) |
             CASE WHEN r IN acc THEN acc ELSE acc + r END
         )
     ) AS uniqueRelationships
RETURN m, uniqueRelationships, uniqueNodes;
```

Both approaches require considering graph size. Database-side reduction creates and processes paths in Neo4j memory; client-side reduction may transfer more data to the application and increase client-side memory usage. Choose based on the actual number of paths and data size.

### When Returning All Nodes Along the Paths

If the goal is to return all entities appearing in the paths—not just hydrate a single root—you can return the paths directly:

```cypher
MATCH path = (root:SomeEntity {number: $number})
             -[:SOME_RELATION_TO*]-(:SomeEntity)
RETURN path;
```

This is a different case from a query that only wants to return one root with its relationship branches. Paths may appear as multiple records, each linking nodes in the graph; SDN can populate and return the related nodes based on the path results. Choose the result shape based on the goal: hydrating a single root entity versus returning a list of all entities along the paths.

## 9. Common Mistakes

| Symptom | Cause | How to Handle |
|---|---|---|
| Root entity appears duplicated | Each relationship creates a record with the same root | Collect relationships and related nodes with `collect()` |
| Relationship collection is missing elements | Query only returns a subset of edges per record | Return all relationships and target nodes in one record per root |
| Root disappears when there are no relationships | Using mandatory `MATCH` on the relationship branch | Use `OPTIONAL MATCH` followed by `collect()` |
| Collection contains duplicate elements | Multiple relationship branches create a Cartesian product | Collect each branch in a subquery or use `DISTINCT` where appropriate |
| `@RelationshipProperties` lacks target node | Query returns only relationships without the nodes at the other end | Return both the relationships and the related nodes |
| Cannot map path to entity | Returning `PATH` when mapping expects nodes and relationships | Use `nodes(path)` and `relationships(path)` and collect them |
| Root is hydrated but deeper entities are missing | Query only collects one level of relationships | Identify the graph to load and collect nodes/edges at deeper levels |

## 10. Workflow for Designing a Custom Query for an Entity Graph

Before writing `@Query`, clearly define the shape of the data to return:

1. **Choose the root node.** Identify which entity is the primary result of the repository method.
2. **List the relationships to hydrate.** Specify type, direction, the node at the other end, and properties on the relationship.
3. **Check record count per root.** Each root needs exactly one record after aggregation.
4. **Collect relationship branches.** Use `collect(r)` and `collect(p)`; for multiple independent branches, consider subqueries to avoid Cartesian products.
5. **Preserve the root when relationships do not exist.** Use `OPTIONAL MATCH` if the method should return the entity even when collections are empty.
6. **Handle deep graphs.** Extract nodes and relationships from paths; choose whether to reduce data on the database or client side.
7. **Verify the record shape.** Test with data having 0, 1, and multiple relationships; confirm one record per root and that collections have no missing or duplicate items.

## 11. Testing Result Mapping

You should test using Neo4j Test Harness or Testcontainers with representative data. A test suite should include:

- A root with no relationships, to confirm `OPTIONAL MATCH` preserves the root and produces empty collections.
- A root with one relationship, to verify the basic case.
- A root with multiple relationships of the same type, to confirm `collect()` returns all edges and target nodes.
- Multiple roots, to confirm each root appears only once in the result set.
- Two independent relationship branches, to catch Cartesian products and duplicate elements.
- Relationships with properties, to confirm edge properties and `@TargetNode` are hydrated.
- A graph with multi-level paths, to verify deeper node and relationship lists.

In addition to checking entity counts, inspect identities, relationship properties, nodes at the other end, and graph edges after mapping. A result with the right number of roots but missing relationships is still invalid for the domain model.

## 12. Key Principles to Remember

- Spring Data Neo4j processes custom queries record by record; do not produce multiple records for the same root and expect the framework to merge them automatically.
- For one-to-many relationships, use `collect()` to gather relationships and related nodes into one record per root.
- Return both the relationship and the node at the other end when mapping `@RelationshipProperties`.
- Use `OPTIONAL MATCH` when you need to preserve the root even without relationships.
- When there are multiple relationship branches, avoid Cartesian products; aggregate each branch independently where appropriate.
- To map deep graphs, extract `nodes(path)` and `relationships(path)`; do not assume SDN maps `PATH` directly into an entity graph.
- If you want to return all entities along a path, recognize that this is a different use case from hydrating a single root.
- Always verify record counts, collections, and identities with integration tests.

A good custom query does not just find the right nodes. It must return data in a shape that Spring Data Neo4j can map accurately. Keeping one complete record per root entity allows the framework to construct the relationship graph properly, avoid duplicate roots, prevent missing edges, and ensure the repository returns an object graph matching the domain model.

## References

- [Spring Data Neo4j 8.2.0 – Custom queries](https://docs.spring.io/spring-data/neo4j/reference/8.2/appendix/custom-queries.html)
- [Spring Data Neo4j – Custom queries and custom mappings](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Neo4j Cypher Manual – Aggregating functions](https://neo4j.com/docs/cypher-manual/current/functions/aggregating/)
- [Neo4j Cypher Manual – Subqueries](https://neo4j.com/docs/cypher-manual/current/subqueries/)
