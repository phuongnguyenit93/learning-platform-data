# Multiple link paths to the same node and object duplication issues

## Lesson Objectives

In Neo4j, a node can be reached through multiple relationships or multiple different paths. For example, a customer can see the same product through a placed order and through a wishlist. Even with multiple paths, that product is still a single node in the graph.

When querying with Cypher and mapping results into Java entities with Spring Data Neo4j (SDN), you must distinguish between node, relationship, path, and record. If a query returns multiple records for the same root node, the entity list may repeat the root object or each record may only contain a subset of relationships. If multiple query branches are combined improperly, results can also be multiplied by a Cartesian product.

This lesson explains how to identify forms of duplication, use `DISTINCT` and `collect()` in the right places, aggregate results into one record per root node, map distinct relationships separately, and test the object graph after reading data.

## 1. Distinguishing node, relationship, path, and record

Consider the following e-commerce graph:

```mermaid
graph LR
    C[Customer] -->|PLACED| O[Order]
    O -->|CONTAINS| P[Product]
    C -->|WISHLISTED| P
    C -->|RECOMMENDED| P
```

The same `Product` node can be found via three paths:

- The customer placed an order, and the order contains the product.
- The customer added the product to their wishlist.
- The system recommended the product to the customer.

Three paths do not create three product nodes. They are three ways of reaching the same node, possibly traversing different relationships.

Four concepts must be distinguished:

| Concept | Meaning | Example |
|---|---|---|
| Node | Entity stored in the graph | A `Product` with `id = "P-100"` |
| Relationship | A directed, typed edge that may carry properties | `WISHLISTED` from customer to product |
| Path | A contiguous sequence of nodes and relationships | `Customer → Order → Product` |
| Record | One row in a Cypher query result | One combination of `customer`, `order`, `product` values |

A node can appear in multiple paths. A relationship can also appear in multiple paths. However, each time a path or matching combination is returned, Cypher can produce a separate record. Therefore, the number of records does not equal the number of unique nodes.

At the Java layer, an entity is an object representing a node. Relationship properties can be represented by a separate object representing the edge. Do not equate the number of objects in a collection with the number of nodes or relationships in the graph unless the query has been properly aggregated and deduplicated.

## 2. Why can Cypher results repeat the root node?

Suppose a movie has multiple actors. The following query retrieves the movie and each `ACTED_IN` relationship:

```cypher
MATCH (m:Movie {title: $title})<-[r:ACTED_IN]-(p:Person)
RETURN m, r, p
```

If the movie has five actors, the query returns five records. In every record, `m` is still the same movie node, while `r` and `p` change:

| Record | `m` | `r` | `p` |
|---|---|---|---|
| 1 | The Graph | ACTED_IN of actor A | A |
| 2 | The Graph | ACTED_IN of actor B | B |
| 3 | The Graph | ACTED_IN of actor C | C |
| 4 | The Graph | ACTED_IN of actor D | D |
| 5 | The Graph | ACTED_IN of actor E | E |

If the repository maps each record into a `Movie` inside `List<Movie>`, the list can contain multiple results carrying the same root node. Each result would also only contain a portion of the movie's relationship data. This is a query result shape issue, not Neo4j creating extra movie nodes.

SDN processes custom query results record by record. For a root entity that needs to be loaded together with its relationship branches, return the complete data for that entity in a single record. SDN documentation illustrates aggregating related relationships and nodes using `collect()` to produce one record per root node.

## 3. Aggregating relationships and nodes with collect()

The example query above can be rewritten by collecting the relationships and actor nodes:

```cypher
MATCH (m:Movie {title: $title})<-[r:ACTED_IN]-(p:Person)
RETURN m, collect(r), collect(p)
```

The result now consists of one record for the matched movie:

- `m`: the root movie node.
- `collect(r)`: the list of `ACTED_IN` relationships.
- `collect(p)`: the list of actor nodes.

SDN can use this record containing the full set of nodes and relationships to build the object graph for `Movie`. When a query may match the same node or relationship across multiple paths, consider using `DISTINCT` inside each collection:

```cypher
MATCH (m:Movie {title: $title})<-[r:ACTED_IN]-(p:Person)
RETURN m, collect(DISTINCT r), collect(DISTINCT p)
```

The two collections serve different roles:

- `collect(DISTINCT p)` retains each actor node once, based on graph node identity.
- `collect(DISTINCT r)` retains each individual relationship. Two distinct relationships are still preserved even if they share the same source and target nodes.

Do not replace `collect(DISTINCT r)` by collecting only target nodes if business logic needs per-edge details. One actor may play multiple roles in the same movie; each relationship may carry a different list of roles even though they point to the same `Person` node.

If you want to query multiple relationship types pointing to the same node type, you can match those types in one pattern:

```cypher
MATCH (m:Movie {title: $title})<-[r:DIRECTED|REVIEWED|ACTED_IN]-(p:Person)
RETURN m, collect(DISTINCT r), collect(DISTINCT p)
```

This collects relationships sharing the `Person` target node type into a single result attached to the movie. The entity model must clearly declare the corresponding relationships so SDN maps each type properly.

## 4. Using DISTINCT when only unique nodes are needed

If a screen only needs a unique list of products a customer encountered across different paths, without preserving details of each relationship, you can use `UNION` or `DISTINCT`.

Example using `UNION` to combine two ways of finding products:

```cypher
MATCH (c:Customer {id: $customerId})-[:WISHLISTED]->(p:Product)
RETURN p

UNION

MATCH (c:Customer {id: $customerId})-[:PLACED]->(:Order)-[:CONTAINS]->(p:Product)
RETURN p
```

`UNION` eliminates duplicate rows across the combined result. If a product is both in the wishlist and in an order, that node is returned only once.

If the paths can be expressed in a single query, use `WITH` and `collect(DISTINCT ...)` to aggregate by root node:

```cypher
MATCH (c:Customer {id: $customerId})-[:WISHLISTED|RECOMMENDED]->(p:Product)
WITH c, collect(DISTINCT p) AS products
RETURN c, products
```

In this example, each customer gets one unique product collection from two relationship types. If the query also needs to return metadata from each edge, collect the relationships separately:

```cypher
MATCH (c:Customer {id: $customerId})-[r:WISHLISTED|RECOMMENDED]->(p:Product)
RETURN c, collect(DISTINCT r), collect(DISTINCT p)
```

Choose the deduplication approach according to the exact result semantics:

| Goal | Approach |
|---|---|
| One row per product node | `RETURN DISTINCT p` |
| One row per root node and product collection | `RETURN c, collect(DISTINCT p)` |
| Preserve all edges and target nodes | Collect both `collect(DISTINCT r)` and `collect(DISTINCT p)` |
| Keep each path distinct | Return the path or path-describing data; do not deduplicate solely by node |

`DISTINCT` only eliminates duplicate values based on the selected expressions in the record. If a record also includes different relationship types or properties, the same node can still appear across multiple records because the full records are not identical.

## 5. Avoiding Cartesian products when querying multiple branches

A common mistake is matching multiple independent branches in the same query:

```cypher
MATCH (m:Movie {title: $title})<-[a:ACTED_IN]-(actor:Person)
MATCH (m)<-[d:DIRECTED]-(director:Person)
RETURN m, a, actor, d, director
```

Suppose the movie has five `ACTED_IN` relationships and two `DIRECTED` relationships. Combining the two branches can produce ten records (5 × 2). Each actor is repeated for every director, and each director is repeated for every actor. If you keep adding a `REVIEWED` branch, the number of intermediate combinations multiplies further.

You can isolate each branch into a subquery and aggregate results independently:

```cypher
MATCH (m:Movie {title: $title})

CALL {
    WITH m
    OPTIONAL MATCH (m)<-[a:ACTED_IN]-(actor:Person)
    RETURN collect(DISTINCT a) AS actingRelationships,
           collect(DISTINCT actor) AS actors
}

CALL {
    WITH m
    OPTIONAL MATCH (m)<-[d:DIRECTED]-(director:Person)
    RETURN collect(DISTINCT d) AS directingRelationships,
           collect(DISTINCT director) AS directors
}

RETURN m,
       actingRelationships,
       actors,
       directingRelationships,
       directors
```

Each subquery aggregates one branch before its result is combined with the remaining branch. `OPTIONAL MATCH` retains the movie node even when there are no actors or directors; `collect()` over unmatched values returns an empty collection.

This pattern is useful for custom projections or DTOs containing multiple independent collections. When using the result to directly hydrate a `@Node` entity, keep the record structure and column names/types compatible with the mapping SDN expects. Verify with integration tests for your exact SDN version; do not assume every collection alias automatically matches every `@Relationship` field.

## 6. Deeper paths: collecting nodes and relationships from paths

In multi-hop graph traversal queries, a node can appear in multiple paths. For example, a person can connect to the same target person through multiple chains of friendships. SDN does not automatically map a path object simply because a query returns a path variable. You must extract nodes and relationships from the path.

Example returning the root along with lists of nodes and relationships along the paths:

```cypher
MATCH p = (root:Person {id: $personId})-[:KNOWS*1..3]-(other:Person)
RETURN root, collect(nodes(p)), collect(relationships(p))
```

The `nodes(p)` and `relationships(p)` expressions return lists per path. Collecting them creates nested list structures; SDN supports processing nested lists of nodes/relationships in custom queries when the record contains sufficient data to construct the entity.

If duplicate nodes or relationships across paths must be removed directly in the database, you can collect the paths and then flatten and deduplicate using `reduce()`. That approach is more complex and requires memory consideration because the database must hold the path set for processing. Another option is returning nested lists for client-side mapping to handle. Choose based on data size and measure both database cost and application cost.

For deep queries, always bound path length whenever business rules allow. Unbounded depth patterns on large graphs can generate rapidly growing path counts, resulting in huge collections and high memory consumption.

## 7. Mapping the same node via multiple relationships in SDN

SDN maps node entities and relationships according to metadata declared in the domain model. When a node can be reached through multiple relationships, determine whether the application wants to store references to the node, or keep each relationship as a separate object.

### Only the target node is needed

If you only need the list of people associated with a movie, declare the relationship field directly:

```java
@Node("Movie")
public class Movie {

    @Id
    private String title;

    @Relationship(type = "ACTED_IN", direction = Direction.INCOMING)
    private Set<Person> actors = new LinkedHashSet<>();

    // Constructors, getters, and setters omitted.
}
```

The `actors` field fits when what the application needs is a unique set of `Person` nodes. If the same person appears via multiple paths and business logic does not care about individual paths or edges, a set of nodes is a simple representation.

However, if two relationships to the same person carry different properties, storing only `Set<Person>` cannot fully describe the data on each edge. In that case, model relationship properties.

### Each individual relationship must be preserved

For example, one person may play multiple roles in the same movie. Each `ACTED_IN` relationship can store a list of roles:

```java
@Node("Movie")
public class Movie {

    @Id
    private String title;

    @Relationship(type = "ACTED_IN", direction = Direction.INCOMING)
    private List<CastMember> cast = new ArrayList<>();

    // Constructors, getters, and setters omitted.
}

@RelationshipProperties
public class CastMember {

    @RelationshipId
    private Long id;

    private List<String> roles;

    @TargetNode
    private Person person;

    // Constructors, getters, and setters omitted.
}

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    // Constructors, getters, and setters omitted.
}
```

In this model:

- `Movie` is the root node.
- `CastMember` represents each `ACTED_IN` relationship.
- `@RelationshipId` identifies each individual relationship.
- `roles` is a property of the relationship.
- `@TargetNode` points to the `Person` node.

Use `List<CastMember>` when each edge is an independent fact that must be preserved. If using `Set`, the `equals()` and `hashCode()` rules of the relationship class must accurately reflect relationship identity; if based only on the target node, two different edges to the same person could be treated as equal and dropped by the Java set.

With relationship properties, do not deduplicate solely by target node when each edge carries its own meaning. Two relationships can point to the same node while having different `roles`, `since`, `source`, or status values.

## 8. Entity identity and equals/hashCode

A Neo4j node has its own storage identity. In an SDN entity, the `@Id` field represents the identifier the application uses to recognize the entity according to its mapping configuration. When comparing the same entity retrieved from two queries or two transactions, do not rely on Java reference equality `==` to determine whether they represent the same node.

If the domain model needs to compare entities, define `equals()` and `hashCode()` using a stable identifier appropriate for the entity lifecycle. Avoid using mutable properties such as name, status, or relationship lists as comparison keys. For new entities without an ID yet, design appropriate equality rules so two unsaved objects are not treated as equal merely because both have a `null` ID.

Also distinguish:

- Two Java objects can represent the same node if they share the same persistent identifier.
- Two different relationships can connect the same pair of nodes.
- Two different paths can pass through the same node or relationship.
- Two records can contain the same node with different relationships or properties.

Therefore, deduplicate at the right layer. Use `DISTINCT` in Cypher to control query results, use `@RelationshipProperties` to preserve edge identity, and use `equals/hashCode` on stable IDs when domain logic needs entity comparison.

## 9. Testing to detect duplicate objects

An integration test should intentionally construct data to verify error-prone scenarios:

1. A root node with multiple relationships of the same type to multiple target nodes.
2. The same target node reached via two different relationship types.
3. Two distinct relationships connecting the same pair of nodes with different properties.
4. A multi-branch query whose potential unaggregated row count is the product of the collections.
5. A node having no relationships on one branch matched with `OPTIONAL MATCH`.

Example test with a repository returning a movie and its cast list:

```java
@DataNeo4jTest
class MovieRepositoryTest {

    @Autowired
    private MovieRepository movieRepository;

    @Test
    void shouldMapOneMovieWithAllActors() {
        // Create one Movie and multiple Person nodes linked by ACTED_IN.
        // Call the custom query that aggregates relationships and nodes with collect().
        // Verify there is only one root Movie in the result.
        // Verify all required actors and relationships are present.
    }
}
```

When relationship properties exist, also assert the relationship count and the ID of each relationship. If two edges point to the same `Person`, verify both edges remain present with their own properties. For multi-path queries, verify the unique node list and unique relationship list according to business requirements.

Useful assertions include:

- The number of returned root entities matches the expected number of root nodes.
- Root entity IDs are not duplicated in the result.
- Each required target node appears the expected number of times.
- Every independent relationship is preserved, even when sharing the same target node.
- No collection has its element count multiplied by a Cartesian product.
- Branches without data return empty collections when using `OPTIONAL MATCH`.

## 10. Performance and query design principles

**Aggregate data in the database when appropriate.** `collect()` helps return one record per root node, reducing root duplication on the application side. However, large collections also consume database and client memory. Only collect the branches needed for the use case.

**Avoid Cartesian products.** Split independent branches into subqueries and aggregate each branch. Do not rely on a trailing `DISTINCT` to mask a query that already generated millions of intermediate combinations.

**Choose the right deduplication level.** Use `DISTINCT node` when unique nodes are needed; use `DISTINCT relationship` when each edge must appear once; do not discard relationships simply because they share the same source and target nodes.

**Bound paths.** For multi-hop traversal queries, use finite depth whenever business rules permit. Unbounded paths can generate many repeating paths or huge combinations.

**Return only required data.** If a screen only needs product names and occurrence counts, use a projection/DTO instead of hydrating the entire object graph.

**Measure with execution plans.** Use `EXPLAIN` to inspect the plan and `PROFILE` to observe row counts, operators, and actual data volume. Compare record counts before and after aggregation to catch row multiplication.

## 11. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Returning `root, relationship, target` as multiple records for the same root | Entity list has repeated roots or relationships are only partially loaded | Aggregate relationships and targets with `collect()` to get one record per root |
| Using `DISTINCT target` even though each relationship has its own properties | Loses data from distinct edges pointing to the same target | Collect both relationships and target nodes separately |
| Matching multiple independent branches in the same record | Creates a Cartesian product and duplicates elements in collections | Aggregate each branch inside a subquery |
| Returning a path expecting SDN to infer the entire object graph automatically | Paths are not automatically hydrated into an entity graph | Extract `nodes(path)` and `relationships(path)` and collect them |
| Using `Set<Target>` to store multiple edges to the same target | Fails to preserve each relationship as an independent fact | Use `@RelationshipProperties` and a collection of relationship objects |
| Relationship equals/hashCode relies only on target | Different relationships may be dropped by the Set | Use relationship identity or use List when each edge must be retained |
| Testing only a single simple path | Fails to catch duplication from multiple paths or branches | Create fixtures with shared target nodes and multiple relationships |

## 12. Self-check

1. Why can a node appear in multiple Cypher records even though the graph stores only one node?
2. What result shape does SDN expect when a custom query hydrates one root together with multiple relationships?
3. How do `collect(DISTINCT p)` and `collect(DISTINCT r)` differ?
4. When is `UNION` suitable for merging target nodes from multiple paths?
5. Why can two independent MATCH branches create a Cartesian product?
6. When two relationships point to the same node but carry different properties, what entity type should be used to map them?
7. Why should you not use `==` to check whether two objects represent the same Neo4j node?
8. How can you test that results do not repeat the root while still preserving all relationships?

Create a movie with multiple actors, where one person plays two roles. Run a query returning `m, r, p` to observe the record count, then switch to `collect(DISTINCT r)` and `collect(DISTINCT p)`. Compare the node count, relationship count, and mapping result via the repository. Next, create two independent branches to observe a Cartesian product and then split them into separate aggregating subqueries.

## References

- [Spring Data Neo4j — Custom queries: Queries with relationships](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j — Object Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping.html)
