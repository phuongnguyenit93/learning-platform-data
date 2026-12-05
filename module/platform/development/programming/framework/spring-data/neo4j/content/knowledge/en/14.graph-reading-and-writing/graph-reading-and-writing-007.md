# Loading Graphs by Mapped Relationships and the Risk of Over-Fetching

In Spring Data Neo4j, an entity can contain multiple relationships mapped with `@Relationship`. When reading an entity, the application often wants to fetch related nodes as well for display or business processing. However, one node can connect to many other nodes, and those nodes in turn have their own relationships. If loading goes too deep or too wide, an operation intended to read a single entity can pull in a massive portion of the graph.

Therefore, read query design must clearly specify **which root nodes to load, which relationships to include, and how deep to traverse**. Spring Data Neo4j supports mapping data according to the entity model; Cypher provides control over the queried pattern; projections return only the data that a screen or business operation actually needs.

## 1. Entity Graphs Formed from Mapped Relationships

Suppose an application manages people and movies. A person can act in many movies, and a movie can feature many people:

```text
(Person)-[:ACTED_IN]->(Movie)
```

Simple entities can be declared as follows:

```java
@Node("Person")
public class Person {
    @Id
    private String personId;

    private String name;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private List<Movie> movies = new ArrayList<>();
}

@Node("Movie")
public class Movie {
    @Id
    private String movieId;

    private String title;
}
```

`Person.movies` describes the `Movie` nodes connected from the `Person` node via the `ACTED_IN` relationship. When Spring Data Neo4j maps a `Person`, this relationship is part of the entity model and can be loaded according to the read query.

Suppose each movie is also connected to multiple categories, and each category has many movies:

```text
(Person)-[:ACTED_IN]->(Movie)-[:IN_CATEGORY]->(Category)
```

If you need to read people, movies, and categories, the data to fetch already spans more than one relationship hop. If traversal continues from `Category` to other movies and then to the people who participated in those movies, the scope can grow very rapidly.

## 2. Load Depth and Data Scope

Depth describes the number of relationship hops traversed from the root node when hydrating an entity graph. For the `Person → Movie → Category` chain:

| Depth | Illustrative Scope |
|---|---|
| `0` | Root `Person` node only |
| `1` | `Person` and directly connected `Movie` nodes |
| `2` | Adds `Category` nodes connected to `Movie` |
| `3` | Can continue fetching subsequent relationships from `Category` |

The actual depth also depends on the relationships declared in the entity, the read API, Cypher queries, and the Spring Data Neo4j version in use. Do not assume all repository methods load the entire graph or that all custom queries automatically expand relationships according to the same rule.

With `Neo4jTemplate`, you can specify depth when reading an entity using an API with a depth parameter, for example:

```java
Optional<Person> person = neo4jTemplate.findById(
    personId,
    Person.class,
    1
);
```

Here, depth `1` requests loading the root node along with one hop of mapped relationships. When a different scope is needed, choose a depth appropriate to the use case. Check the API of your project's Spring Data Neo4j version for the corresponding overload; depth configuration can vary across library generations.

Do not increase depth just to "make sure there is enough data." Each relationship level can significantly increase the number of nodes and relationships to process.

## 3. Why Over-Fetching Data Is Dangerous

A node can have many outgoing or incoming relationships. If each node has an average of `b` matching relationships and the query traverses `d` levels deep, the number of elements can grow roughly exponentially:

\[
1 + b + b^2 + \dots + b^d
\]

For example, if each person has 20 movies and each movie has 8 categories or additional links, expanding multiple levels can produce thousands of intermediate elements. Real-world graphs can also contain cycles and multiple paths leading to the same node, making intermediate results even larger than expected.

Over-fetching data can lead to:

- **Increased query latency:** Neo4j must traverse many relationships and materialize many results.
- **High memory consumption:** The driver, mapper, and application must hold many nodes, relationships, and Java objects.
- **Increased network traffic:** unneeded data is still transferred from Neo4j to the application.
- **Higher mapping overhead:** Spring Data Neo4j must convert graph data into an object graph and manage entity identities.
- **Greater risk of reference cycles in the application layer:** entities can reference one another reciprocally, causing recursive JSON serialization or object logging if uncontrolled.
- **Difficult pagination:** when joining multiple relationships, row limits can truncate relationship data or result in fewer root nodes per page than expected.

The goal of a good read query is not to fetch the largest possible graph, but to fetch the exact slice of the graph required for a specific operation.

## 4. Using Repositories for Standard Reads

Repositories are well suited for reading entities by ID or by property. For example:

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {
    Optional<Person> findByPersonId(String personId);
}
```

A service can use the repository to retrieve entities according to the declared mapping. If a screen only needs a person's name and movie titles, consider whether loading the full entity graph is necessary. For an operation that only displays summary information, a projection can significantly reduce the amount of data read.

A repository is the natural choice when business logic needs to work with an entity and its relationships. However, if a use case requires a very specific data shape or needs to strictly limit which relationships are read, consider `@Query` with explicit Cypher.

## 5. Controlling Graph Shape with @Query

With custom Cypher queries, `MATCH` and `OPTIONAL MATCH` patterns determine which part of the graph is retrieved. When mapping results into an entity with relationships, the query must return the nodes and relationships needed for Spring Data Neo4j to construct the entity graph.

Example of reading a person together with the movies they acted in:

```java
@Query("""
    MATCH (p:Person {personId: $personId})
    OPTIONAL MATCH (p)-[r:ACTED_IN]->(m:Movie)
    RETURN p, collect(r), collect(m)
    """)
Optional<Person> findPersonWithMovies(@Param("personId") String personId);
```

This query:

1. Finds the `Person` node by `personId`.
2. Uses `OPTIONAL MATCH` to still retain the person if they have no movies yet.
3. Returns the root node, `ACTED_IN` relationships, and `Movie` nodes so the mapper has data to build the `movies` collection.

If you return only `p` without returning the relationships and target nodes to be mapped, the relationship collection may not be populated as expected. With custom queries, ensure every element required for mapping is included in the returned result.

When there are multiple relationship branches, control intermediate row counts. You can collect each branch separately with `collect()` or split into smaller queries to avoid Cartesian row multiplication caused by joining multiple collections in a single pattern.

### MATCH vs. OPTIONAL MATCH

`MATCH` requires the pattern to exist. If a person has not acted in any movies, the query:

```cypher
MATCH (p:Person {personId: $personId})-[:ACTED_IN]->(m:Movie)
RETURN p, m
```

will not return that person at all. Use `OPTIONAL MATCH` when the relationship is optional and you still want to keep the root node:

```cypher
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[r:ACTED_IN]->(m:Movie)
RETURN p, collect(r), collect(m)
```

`collect()` ignores `null` values, so when no relationships exist, it produces an empty collection for the aggregated result. This preserves the root node and cleanly represents optional relationships.

## 6. Using Projections When a Full Entity Graph Is Not Needed

If a screen only needs summary data, do not load the entire entity graph only to discard most of it. You can define a projection to return only the required fields:

```java
public interface PersonMovieSummary {
    String getPersonName();
    List<String> getMovieTitles();
}
```

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {personId: $personId})
        OPTIONAL MATCH (p)-[:ACTED_IN]->(m:Movie)
        RETURN p.name AS personName,
               collect(m.title) AS movieTitles
        """)
    Optional<PersonMovieSummary> findSummary(
        @Param("personId") String personId
    );
}
```

This projection returns only the person's name and a list of movie titles. It does not require the application to instantiate full `Movie` objects with all their properties or further relationships.

Aliases in `RETURN` must match the projection's getter names. For complex projection types or multi-level results, check the mapping rules of your SDN version; if you need explicit conversion control, you can use a DTO with `Neo4jClient`.

Projections are well suited for:

- List views and summary cards.
- Summary or statistical reports.
- APIs exposing only a limited subset of fields.
- Validation or check operations that do not need a full entity loaded.

## 7. Avoiding Row Multiplication When Loading Multiple Collections

Suppose a person has multiple movies and multiple skills:

```text
(Person)-[:ACTED_IN]->(Movie)
(Person)-[:HAS_SKILL]->(Skill)
```

The following query joins both branches:

```cypher
MATCH (p:Person {personId: $personId})-[:ACTED_IN]->(m:Movie)
MATCH (p)-[:HAS_SKILL]->(s:Skill)
RETURN p, m, s
```

If that person has 10 movies and 6 skills, the intermediate result can have 60 rows because every movie pairs with every skill. If data is then aggregated carelessly, the movie and skill lists can contain duplicates.

You can aggregate the two branches separately using subqueries:

```cypher
MATCH (p:Person {personId: $personId})
CALL {
    WITH p
    OPTIONAL MATCH (p)-[:ACTED_IN]->(m:Movie)
    RETURN collect(DISTINCT m.title) AS movieTitles
}
CALL {
    WITH p
    OPTIONAL MATCH (p)-[:HAS_SKILL]->(s:Skill)
    RETURN collect(DISTINCT s.name) AS skillNames
}
RETURN p.name AS personName, movieTitles, skillNames
```

Each subquery aggregates a separate branch, avoiding cross-multiplication between collections. Subquery syntax depends on the Neo4j version; verify support on the deployed server. For simpler cases, you can issue separate queries or use `Neo4jClient` to assemble the DTO in the service.

## 8. Paginating Root Nodes Before Expanding Relationships

Paginating directly over results that join multiple relationships can yield fewer root nodes per page than expected or cut off part of the last node's relationships. For example, `LIMIT 20` after joining `Person` with `Movie` limits the result to 20 rows, not necessarily 20 people.

A controllable strategy is to paginate the list of root node IDs first:

```cypher
MATCH (p:Person)
WHERE p.active = true
RETURN p.personId AS personId
ORDER BY p.name, p.personId
SKIP $skip
LIMIT $pageSize
```

Then load relationships for that exact set of IDs:

```cypher
MATCH (p:Person)
WHERE p.personId IN $personIds
OPTIONAL MATCH (p)-[r:ACTED_IN]->(m:Movie)
RETURN p, collect(r), collect(m)
ORDER BY p.name
```

In the application, you can execute the first step with a repository returning a list of `personId` values, and the second step with a repository or `Neo4jClient` returning the corresponding graph/projection. If you need to preserve the exact ordering from the first page, carry the ID ordering forward or sort results in the application according to the original ID order.

When data changes continuously between the two queries, consider transaction boundaries and page consistency. If both queries do not execute within an appropriate snapshot, a node could be updated or deleted between fetching IDs and loading the graph.

## 9. Limiting Cypher Breadth and Depth

Do not query the whole graph when you only need a small neighborhood. Avoid unbounded patterns like:

```cypher
MATCH path = (p:Person)-[*]-(n)
WHERE p.personId = $personId
RETURN path
```

Unbounded `[*]` can expand across huge numbers of paths. If the business logic only needs up to three hops, bound the length:

```cypher
MATCH path = (p:Person)-[*1..3]-(n)
WHERE p.personId = $personId
RETURN path
LIMIT 100
```

Even bounded lengths can generate many paths, so add appropriate labels, relationship types, directions, and filter conditions. `LIMIT` caps the number of returned rows, but it does not guarantee Neo4j only traverses that many nodes in every execution plan.

Best practices:

- Query only the necessary labels and relationship types.
- Expand only in business-meaningful directions whenever possible.
- Bound path lengths instead of traversing unbounded patterns.
- Filter root nodes using conditions on appropriately indexed properties.
- Avoid returning `path` or full nodes if only a few properties are needed.
- Use `EXPLAIN` and `PROFILE` against realistic data to inspect row counts, operators, and execution costs.

## 10. Checking Metrics and Graph Read Quality

When a read API is slow, identify which stage is expensive: finding the root node, expanding relationships, producing intermediate rows, transferring data, or mapping objects. Start by profiling the query in Neo4j:

```cypher
PROFILE
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[:ACTED_IN]->(m:Movie)
RETURN p, collect(m)
```

Evaluate:

- The number of nodes and relationships traversed.
- The number of intermediate rows before aggregation.
- Whether an index is used to look up the root node.
- Whether any unnecessary expansions occur.
- The size of the returned payload compared to what the screen actually uses.

In the Java layer, monitor query latency, collection element counts, response payload size, and serialization time. A fast Neo4j query can still produce a large response and bottleneck while converting objects to JSON.

Do not use one fixed depth for every use case merely out of convenience. A detail screen may need several relationships; a list screen may only need a projection; an analytics job may need aggregation rather than loading an entity graph.

## 11. Choosing an API Based on Read Goal

| Goal | Approach | Reason |
|---|---|---|
| Read an entity and relationships needed for business logic | Repository or `Neo4jTemplate` | Uses declared entity mapping and chooses an appropriate depth. |
| Precisely control which nodes/relationships are fetched | `@Query` with Cypher | The query pattern defines the graph shape. |
| Return summary data | Interface projection or DTO | Fetches only the required fields. |
| Compute or aggregate data | Cypher aggregation, `Neo4jClient` | Pushes filtering/aggregation to the database and avoids loading unneeded objects. |
| Read large graphs paginated | Paginate root IDs, then load needed relationships | Prevents join row limits from truncating root nodes. |
| Traverse multi-hop networks | Cypher with bounded length and explicit filters | Controls traversal scope. |

## 12. Summary

Spring Data Neo4j maps nodes and relationships declared on entities into an object graph. When reading, determine the necessary depth and relationship scope; `Neo4jTemplate` provides APIs to specify depth in supported read operations. For custom queries, Cypher dictates the graph shape and must return the nodes and relationships the mapper needs to construct entities.

Unnecessarily deep or wide loading increases node counts, relationship counts, intermediate rows, memory usage, network traffic, and mapping time. Use projections for summary views, aggregate collection branches independently, paginate root nodes before expanding relationships, and bound paths. Measure with `EXPLAIN`/`PROFILE` alongside application-level metrics to pick the right read scope for each use case.
