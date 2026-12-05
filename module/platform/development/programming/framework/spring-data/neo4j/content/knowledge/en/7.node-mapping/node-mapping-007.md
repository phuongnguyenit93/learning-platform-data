# Aligning Entities with Actual Nodes, Labels, and Properties

When a Spring Data Neo4j (SDN) application connects to an existing graph with data, the Java classes must match the actual node and relationship structures in Neo4j. An entity can compile cleanly yet still load incomplete data, fail to find nodes, or write labels and properties that differ from the schema other applications rely on.

Therefore, before declaring `@Node`, `@Id`, `@Property`, and `@Relationship`, inspect the actual data to identify primary labels, property names, identifiers, and relationship directions. Only then should you map those elements into Java and verify them with Cypher queries. Annotations describe how SDN maps data; they do not modify or migrate data already stored in the database.

## 1. Distinguishing the Java Model from the Stored Graph

In SDN, an entity is the application's object-oriented view. Nodes and relationships are the actual data structures in Neo4j. Both sides need to agree on meaning and naming, though they do not have to use the exact same names in Java code.

For example, an existing graph might store a movie as follows:

```cypher
(:Film {
    movie_id: "M-101",
    title: "The Graph Journey",
    released: 2024
})
```

The application might use a Java class named `Movie`, with fields `id` and `releaseYear`. SDN needs to be told that `Movie` maps to the `Film` label, `id` maps to the `movie_id` property, and `releaseYear` maps to `released`.

| In the Neo4j Graph | In Java | Mapping Approach |
| --- | --- | --- |
| Label `Film` | Class `Movie` | `@Node("Film")` |
| Property `movie_id` | Field `id` | `@Id` combined with `@Property("movie_id")` |
| Property `released` | Field `releaseYear` | `@Property("released")` |
| Relationship `DIRECTED` | Field `directors` on `Movie` | `@Relationship(type = "DIRECTED", direction = INCOMING)` |
| Relationship `ACTED_IN` with property `role` | Field `cast` | `@RelationshipProperties` and `@TargetNode` |

Do not assume that Java class names must match labels, field names must match properties, or relationship field names must match relationship types. SDN supports differing names through annotations.

## 2. Inspecting Labels and Properties in Neo4j

Before modifying entities, run read queries to see what the graph actually holds. The following query shows labels and property sets for a sample of nodes:

```cypher
MATCH (n)
RETURN labels(n) AS labels,
       keys(n) AS propertyNames,
       n
LIMIT 20
```

To see the common labels and their node counts:

```cypher
MATCH (n)
UNWIND labels(n) AS label
RETURN label, count(*) AS nodeCount
ORDER BY nodeCount DESC
```

Once you know the target label, inspect the actual properties on nodes in that group:

```cypher
MATCH (m:Film)
RETURN m.movie_id AS movieId,
       m.title AS title,
       m.released AS released,
       keys(m) AS allProperties
LIMIT 20
```

`keys(m)` reveals the properties present on each node. Nodes with the same label do not necessarily share the exact same set of properties: some nodes may lack `released`, or carry extra properties written by another application. Neo4j does not store properties with `null` values; therefore, a missing property can indicate data that has not been provided.

Inspecting relationships is just as important as inspecting nodes. The following query shows labels at both endpoints, relationship types, and relationship properties:

```cypher
MATCH (source)-[r]->(target)
RETURN labels(source) AS sourceLabels,
       type(r) AS relationshipType,
       labels(target) AS targetLabels,
       keys(r) AS relationshipProperties
LIMIT 30
```

For example, results might show `Person` connecting to `Film` via `DIRECTED`, and `ACTED_IN` having a `role` property. This provides the basis for declaring `direction` and `@RelationshipProperties` accurately.

If you need to inspect existing constraints and indexes in Neo4j 5, you can run:

```cypher
SHOW CONSTRAINTS;
SHOW INDEXES;
```

These inspection queries are read-only. Never infer a schema from a single node; inspect multiple representative nodes, missing-property cases, and the relationship types that actually appear.

## 3. Aligning Labels with `@Node`

If `@Node` does not specify a label, SDN uses the simple class name as the primary label. For instance, the `Movie` class defaults to the `Movie` label. If the graph uses the `Film` label, declare it explicitly:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Film")
public class Movie {

    @Id
    @Property("movie_id")
    private String id;

    private String title;

    @Property("released")
    private Integer releaseYear;
}
```

Here, `@Node("Film")` sets the primary label to `Film`, while the Java class remains `Movie`. Changing only the Java class name or only the annotation does not automatically update labels on existing nodes. If you want to migrate the schema from `Movie` to `Film`, plan corresponding updates for data, queries, indexes, and constraints.

A node can carry multiple labels, such as `:Film:Searchable`. The primary label identifies the entity type; additional labels can denote shared groups or traits. When mapping an entity, ensure the primary label matches the existing data. Do not pick an additional label as primary simply because it appears on some nodes.

Labels are case-sensitive. `Film`, `film`, and `FILM` are distinct labels. When queries do not return expected results, verify spelling and casing in the database before changing mappings.

## 4. Aligning Properties with Java Fields

If the property name in Neo4j matches the Java field name, SDN maps it by default name. When the two differ, use `@Property` to specify the actual property name.

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Film")
public class Movie {

    @Id
    @Property("movie_id")
    private String id;

    private String title; // maps the title property

    @Property("released")
    private Integer releaseYear;

    @Property("original_title")
    private String originalTitle;
}
```

In this example:

- `id` reads and writes the `movie_id` property.
- `title` keeps the property name `title`.
- `releaseYear` reads and writes the `released` property.
- `originalTitle` reads and writes the `original_title` property.

SDN does not automatically convert camelCase to snake_case. If the graph uses `original_title`, declaring the field `originalTitle` alone is not enough; `@Property("original_title")` is required.

A property may be absent on some nodes. With reference-type fields such as `Integer`, `String`, or `BigDecimal`, the application may receive `null` when the data is absent. Decide clearly which fields are optional and handle nulls in the business layer. If a property is mandatory by domain rules, validate it before writing and consider an appropriate database constraint.

Do not declare a Java field simply because it appeared on a sample node. First determine whether the application actually needs that data. Properties not mapped by the entity do not automatically become Java fields. Conversely, mapped fields with no value do not create Neo4j properties storing `null`.

## 5. Aligning IDs and Actual Identifiers

`@Id` tells SDN which field serves as the entity identifier. This field must match the identification strategy used by the application and database.

If the graph already has a business key such as `movie_id`, map it directly:

```java
@Node("Film")
public class Movie {

    @Id
    @Property("movie_id")
    private String id;

    private String title;
}
```

Before choosing a business key, verify that the value is genuinely stable, present on all managed nodes, and free of duplicates. For example:

```cypher
MATCH (m:Film)
WHERE m.movie_id IS NULL
RETURN count(m) AS missingIds
```

```cypher
MATCH (m:Film)
WHERE m.movie_id IS NOT NULL
WITH m.movie_id AS movieId, count(*) AS occurrences
WHERE occurrences > 1
RETURN movieId, occurrences
ORDER BY occurrences DESC
```

If the graph uses internal IDs or another ID generation strategy, configure it according to the ID mechanism supported by your SDN version and application. Never assume a property named `id` is unique unless the database enforces it. `@Id` is SDN mapping metadata; to guarantee uniqueness under concurrent writes, create a corresponding uniqueness constraint in Neo4j.

Example of creating a constraint for a business key in Neo4j 5:

```cypher
CREATE CONSTRAINT film_movie_id_unique IF NOT EXISTS
FOR (m:Film)
REQUIRE m.movie_id IS UNIQUE
```

Before creating a constraint, resolve any nodes with missing or duplicate IDs. Otherwise, constraint creation will fail due to existing data violating the rule.

## 6. Aligning Relationship Types and Directions

Relationships must match both type and direction relative to the current node. Suppose the graph stores:

```cypher
(:Person)-[:DIRECTED]->(:Film)
(:Person)-[:ACTED_IN {role: "Mira"}]->(:Film)
```

If the `Movie` class represents `Film` nodes and has a field listing participants, the relationship comes **into** the movie node. Therefore, mapping from the `Movie` perspective requires `INCOMING`:

```java
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Relationship.Direction;

@Node("Film")
public class Movie {

    @Id
    @Property("movie_id")
    private String id;

    private String title;

    @Relationship(type = "DIRECTED", direction = Direction.INCOMING)
    private Set<Person> directors;
}
```

From `Movie`, SDN traverses backward along `DIRECTED` relationships to fetch the source `Person` nodes. If the field were on `Person` representing films directed by that person, the same relationship would be `OUTGOING` from `Person`'s perspective.

Do not rely on a field name like `directors` to guess the type or direction. Check the actual relationship pattern in Cypher and explicitly declare both `type` and `direction`. The default direction of `@Relationship` is `OUTGOING`; if the graph stores the reverse direction, omitting `direction` can prevent mapping from following the intended links.

## 7. Mapping Relationships with Properties

The `ACTED_IN` relationship has a `role` property. This belongs to the instance of a person participating in a film, not as a fixed attribute on `Person` or `Film`. SDN uses `@RelationshipProperties` and `@TargetNode` to map this kind of data:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    private String role;

    @TargetNode
    private Person actor;
}
```

On the `Movie` entity, declare the relationship collection with the direction matching the graph:

```java
@Relationship(type = "ACTED_IN", direction = Direction.INCOMING)
private Set<ActingCredit> cast;
```

`ActingCredit` describes the relationship from `Person` to `Film`; `actor` is the node at the other end when viewed from `Movie`. `@RelationshipId` is metadata identifying the Neo4j-managed relationship, not an arbitrary application-generated business key.

If the actual relationship has no properties, you can map directly to the target entity such as `Set<Person>`. If attributes like `role`, `joinedAt`, `source`, or `weight` exist, determine whether they describe the link or a separate node. Data specific to each connection typically fits relationship properties.

## 8. A Practical Alignment Workflow

You can follow this sequence to reduce mapping errors:

1. **Select the node group to map.** Use actual labels to query several representative nodes, including older and newer ones.
2. **Record the labels.** Identify the primary label, additional labels, and exact capitalization.
3. **List the properties.** Record names, data types, whether they are required, and what proportion of nodes carry each property.
4. **Verify identifiers.** Check for nulls, duplicates, and existing uniqueness constraints.
5. **Inspect relationships.** Record types, directions, endpoint labels, and properties on relationships.
6. **Declare annotations.** Apply `@Node`, `@Id`, `@Property`, `@Relationship`, and `@RelationshipProperties` according to the confirmed schema.
7. **Test reads.** Fetch an entity by ID and verify that fields, labels, and relationships map accurately.
8. **Test writes in a test environment.** Save an entity and re-query with Cypher to compare actual nodes/relationships against your original intent.
9. **Check constraints and indexes.** Ensure critical queries have proper data constraints and execution plans.

A concise mapping table helps developers and database administrators verify together:

| Element | Current Graph | SDN Entity | What to Verify |
| --- | --- | --- | --- |
| Primary label | `Film` | `@Node("Film")` on `Movie` | Reads the right movie nodes |
| ID | `movie_id` | `@Id @Property("movie_id")` on `id` | Finds the exact entity, no duplicate IDs |
| Movie title | `title` | `title` | Consistent read/write values |
| Release year | `released` | `@Property("released")` on `releaseYear` | Correct name and data type |
| Directors | `DIRECTED`, `Person -> Film` | `@Relationship(..., INCOMING)` | Traverses the right direction |
| Acting credits | `ACTED_IN` with `role` | `ActingCredit` | Property belongs to the relationship |

## 9. Verifying Mapping with Cypher

After reading entities through a repository or service, inspect the real data with Cypher. For example, inspect a movie node:

```cypher
MATCH (m:Film {movie_id: $movieId})
RETURN labels(m) AS labels,
       properties(m) AS properties
```

Check directors and actors along with relationship properties:

```cypher
MATCH (p:Person)-[r:DIRECTED|ACTED_IN]->(m:Film {movie_id: $movieId})
RETURN p.person_id AS personId,
       type(r) AS relationshipType,
       properties(r) AS relationshipProperties
```

Cypher output helps separate mapping errors from data errors. If Cypher finds no node, check the actual labels and ID. If Cypher finds the node but the entity is missing fields, check property names, data types, and annotations. If the node is right but the relationship collection is empty, check the type, direction, and endpoint labels.

## 10. Common Issues and How to Handle Them

| Symptom | Possible Cause | How to Check or Fix |
| --- | --- | --- |
| Repository finds no nodes | Default primary label differs from actual label | Inspect `labels(n)` and declare `@Node` explicitly |
| ID mismatch or entity not found | `@Id` maps to the wrong property, or ID is null/duplicated | Check the ID property and constraints |
| Java field is always null | Property name does not match field or data is actually absent | Use `keys(n)`, `properties(n)`, and `@Property` |
| Field is not written to the expected key | Missing property alias or schema uses a different naming convention | Declare `@Property` explicitly |
| Relationships are not mapped | Wrong type, direction, or label at the other endpoint | Verify the pattern `(source)-[r:TYPE]->(target)` |
| Relationship properties are missing | Mapped directly to the target node even though the relationship holds data | Use `@RelationshipProperties` and `@TargetNode` |
| Writing data creates unexpected labels/properties | Annotations do not match the current schema | Cross-check metadata before saving and fix mapping |
| Some entities have null fields | Property is absent on those nodes | Determine whether the field is truly required and handle nulls |

## 11. Annotations Do Not Replace Schema Migrations

A common mistake when integrating an existing graph is changing annotations and expecting existing data to adapt automatically. For example, changing `@Node("Movie")` to `@Node("Film")` does not automatically give every old `Movie` node the `Film` label. Similarly, changing `@Property("release_year")` to `@Property("released")` does not automatically migrate stored properties.

If the schema must change, execute a planned migration:

- Identify nodes and relationships to transform using Cypher.
- Check for missing, duplicate, or conflicting data before updating.
- Migrate labels/properties via migration scripts or a controlled data deployment process.
- Update indexes, constraints, Cypher queries, and all applications sharing the graph.
- Verify node counts, relationship counts, and data integrity after migration.
- Switch applications to the new mapping only once the schema is ready.

`@Id`, `@Node`, and mapping annotations do not automatically create business-level uniqueness constraints or indexes. Manage constraints and indexes with the migration/schema tools suited to your project. Never alter production data solely to make a sample entity readable; first confirm that the change aligns with the graph schema and all other applications.

## Conclusion

To ensure SDN entities accurately reflect real nodes, inspect labels, properties, IDs, and relationships directly in Neo4j before declaring annotations. Use `@Node` to specify labels, `@Id` and `@Property` to map identifiers and property names, `@Relationship` to match types and directions, and `@RelationshipProperties` when links carry their own data. Finally, verify with both Cypher queries and application read/write operations. When the graph schema evolves, perform controlled data migrations instead of merely changing Java annotations.
