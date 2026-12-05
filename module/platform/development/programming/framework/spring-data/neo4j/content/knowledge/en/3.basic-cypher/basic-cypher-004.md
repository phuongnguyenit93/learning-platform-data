# CREATE, MERGE, SET, and REMOVE

In Cypher, the four clauses `CREATE`, `MERGE`, `SET`, and `REMOVE` form the core set of operations for building graph structures and modifying data stored in Neo4j. When using Spring Data Neo4j, you can place these statements in repository `@Query` annotations or execute them using APIs such as `Neo4jClient`. Choosing the right clause makes operations predictable, prevents duplicate nodes, and keeps node and relationship state consistent.

The `SPRING_DATA_NEO4J` module focuses on building the graph data layer with node entities, relationships, repositories, and Cypher queries. Therefore, this lesson uses one consistent model throughout: `Person` and `Movie` are the two node types, and the `ACTED_IN` relationship connects a person to a movie. The examples use parameters such as `$personId` and `$name` so they can be reused in an application.

## 1. Graph Model Used in the Examples

Part of the graph looks like this:

```mermaid
flowchart LR
    P[Person\nid, name] -->|ACTED_IN\nrole| M[Movie\nid, title]
```

The Cypher examples assume nodes have identifying `id` properties. In real applications, create unique constraints for identifier keys so Neo4j guarantees each label has only one node with a given ID value:

```cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.id IS UNIQUE;

CREATE CONSTRAINT movie_id_unique IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.id IS UNIQUE;
```

The constraint syntax here follows the Neo4j 5 Cypher style. A unique constraint both enforces uniqueness and creates a backing index for efficient ID lookups. `MERGE` still requires appropriate constraints when multiple transactions may create the same entity concurrently.

## 2. CREATE: Creating New Nodes and Relationships

`CREATE` always creates the graph elements described in the pattern. It does not check whether a similar node or relationship already exists. Therefore, running the same statement again can create duplicate nodes or edges from a business perspective.

Create a `Person` node with initial properties:

```cypher
CREATE (p:Person {id: $personId, name: $name})
RETURN p;
```

`Person` is the label, while `id` and `name` are properties. Values prefixed with `$` are passed in as parameters. `RETURN p` returns the newly created node for display in Neo4j Browser or for result mapping in the data access layer.

You can create multiple nodes and relationships in a single pattern:

```cypher
CREATE (p:Person {id: $personId, name: $personName})
       -[:ACTED_IN {role: $role}]->
       (m:Movie {id: $movieId, title: $movieTitle})
RETURN p, m;
```

The statement above always creates one `Person`, one `Movie`, and one `ACTED_IN` relationship. The `role` property belongs to the relationship because it describes the person's role in that movie. Even if the nodes already exist, `CREATE` still creates new nodes; therefore, only use this pattern when the business operation truly requires creating the entire graph fragment anew.

You can create a relationship between existing nodes by matching them first and then using `CREATE`:

```cypher
MATCH (p:Person {id: $personId})
MATCH (m:Movie {id: $movieId})
CREATE (p)-[r:ACTED_IN {role: $role}]->(m)
RETURN r;
```

If you run this statement again, another relationship is created between the same two nodes. This may be desirable if each occurrence is a separate event, but it is usually unsuitable for relationships that business rules allow only once.

## 3. MERGE: Finding or Creating by Pattern

`MERGE` searches for a given pattern. If the pattern matches existing data, Cypher uses the matched elements; otherwise, it creates the pattern. This is a useful choice for *upsert*-style operations—creating when absent and updating when present.

For example, look up a person by ID and create them if they do not exist yet:

```cypher
MERGE (p:Person {id: $personId})
ON CREATE SET p.name = $name,
              p.createdAt = datetime()
ON MATCH SET p.name = $name,
             p.updatedAt = datetime()
RETURN p;
```

Processing sequence:

1. Neo4j looks for a `Person` node whose `id` equals `$personId`.
2. If not found, `ON CREATE SET` sets the name and creation timestamp.
3. If already present, `ON MATCH SET` updates the name and modification timestamp.
4. `RETURN p` returns the found or newly created node.

Choose a stable property for identification in `MERGE`, typically an ID or business key backed by a unique constraint. Avoid putting frequently changing attributes like `name` into the match criteria:

```cypher
// Prone to creating a new node when the name changes
MERGE (p:Person {id: $personId, name: $name})
RETURN p;
```

If the ID already exists with a different name, the full pattern above does not match. Without a unique constraint, the query can create an extra node with the same ID; with a constraint in place, that creation is rejected due to uniqueness violation. Using the ID as the key and updating the name via `SET` accurately expresses the intent to update the same person.

### MERGE for Relationships

To create a relationship if it does not yet exist, first find or ensure both endpoint nodes, then `MERGE` the relationship:

```cypher
MERGE (p:Person {id: $personId})
MERGE (m:Movie {id: $movieId})
MERGE (p)-[r:ACTED_IN]->(m)
ON CREATE SET r.role = $role,
              r.createdAt = datetime()
ON MATCH SET r.role = $role
RETURN p, r, m;
```

Splitting into three `MERGE` clauses clearly separates handling the two nodes and the edge. If you `MERGE` an entire pattern including both endpoint nodes at once, Neo4j evaluates the existence of the full pattern as a single unit; when the complete pattern does not yet exist, unmatched parts can be created anew. In systems with shared data, that can lead to duplicate nodes if identity constraints are missing.

`MERGE` on relationships is directed. `(p)-[:ACTED_IN]->(m)` and `(m)-[:ACTED_IN]->(p)` are two different patterns. When you need to distinguish roles, timestamps, or event types, clearly determine which properties belong to the relationship and which properties identify the edge. Unique constraints on nodes remain essential when multiple write transactions run concurrently.

## 4. SET: Adding or Updating Properties and Labels

`SET` modifies properties or adds labels to a node. It typically follows `MATCH` or `MERGE` to identify the elements to modify.

### Updating Properties

```cypher
MATCH (p:Person {id: $personId})
SET p.name = $newName,
    p.updatedAt = datetime()
RETURN p;
```

Relationship properties can be updated the same way:

```cypher
MATCH (p:Person {id: $personId})-[r:ACTED_IN]->(m:Movie {id: $movieId})
SET r.role = $newRole
RETURN p, r, m;
```

### Updating from a Map

Cypher supports assigning properties from a map parameter. The two operators `=` and `+=` have different meanings:

```cypher
MATCH (p:Person {id: $personId})
SET p += $changes
RETURN p;
```

- `SET p += $changes` adds new properties and updates properties present in the map; other existing properties on the node are kept.
- `SET p = $replacement` replaces the entire current set of properties with the new map. Old properties not present in the map are removed.

For example, if a node has `{id, name, email, createdAt}` and `$changes` only contains `{name, email}`, `+=` preserves `id` and `createdAt`. If you use `=`, the node only retains the properties in `$replacement`. Therefore, when replacing the entire map, ensure the map contains every property you want to preserve, especially identifying keys.

### Adding Labels

`SET` can also add labels to a node:

```cypher
MATCH (p:Person {id: $personId})
SET p:Verified:Member
RETURN p;
```

After this statement, the node has the two additional labels `Verified` and `Member` alongside `Person`. Labels help classify nodes and can be used in query patterns, indexes, or constraints.

Assigning `null` to a property removes that property from the node:

```cypher
MATCH (p:Person {id: $personId})
SET p.nickname = null
RETURN p;
```

This is one way to remove a property; you can use `REMOVE p.nickname` to express that intent more explicitly.

## 5. REMOVE: Dropping Properties or Labels

`REMOVE` deletes a property from a node or relationship, or removes a label from a node. It does not delete the node or relationship from the graph.

Removing a property from a node:

```cypher
MATCH (p:Person {id: $personId})
REMOVE p.nickname
RETURN p;
```

Removing a property from a relationship:

```cypher
MATCH (p:Person {id: $personId})-[r:ACTED_IN]->(m:Movie {id: $movieId})
REMOVE r.legacyRole
RETURN r;
```

Removing a secondary label:

```cypher
MATCH (p:Person {id: $personId})
REMOVE p:Legacy
RETURN p;
```

After the last statement, the node still retains the `Person` label and any other labels; only `Legacy` is removed. If the goal is to delete nodes or relationships, use the appropriate deletion clauses such as `DELETE` or `DETACH DELETE`, not `REMOVE`.

## 6. Combining Clauses in a Single Operation

A query can locate a node with `MATCH`, update it with `SET`, drop properties or labels with `REMOVE`, and then return the result:

```cypher
MATCH (p:Person {id: $personId})
SET p.name = $name,
    p:Verified
REMOVE p.temporaryCode,
       p:PendingReview
RETURN p;
```

This example renames the person, adds the `Verified` label, and removes the `temporaryCode` property and `PendingReview` label at the same time. Grouping related mutations into a single statement clearly describes the target end state.

### Quick Comparison

| Clause | Effect | Checks if pattern exists? | Common use cases |
|---|---|---|---|
| `CREATE` | Creates nodes or relationships | No | Creating new elements when you are certain they do not exist yet |
| `MERGE` | Matches a pattern or creates it if absent | Yes | Upserting nodes or relationships by key/pattern |
| `SET` | Assigns properties or adds labels | Usually follows `MATCH`/`MERGE` | Updating data, state, or node classification |
| `REMOVE` | Drops properties or labels | Usually follows `MATCH` | Removing optional data or classification labels |

Quick selection guidelines:

- Data is guaranteed to be new and duplicate creation would violate business rules: use `CREATE`.
- You need to ensure an element matching a chosen key exists after the query: use `MERGE`, paired with a suitable unique constraint.
- The element is already identified and needs value or label changes: use `SET`.
- You need to remove a property or label while keeping the node: use `REMOVE`.

## 7. Using Cypher in Spring Data Neo4j

In Spring Data Neo4j, custom queries can be declared with `@Query`. Parameters in Cypher are bound to method parameters by name, and `@Param` can be used to state the mapping explicitly. The following example assumes the application already has a `Person` entity mapped to the `Person` label, with `id` and `name` properties:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MERGE (p:Person {id: $personId})
        ON CREATE SET p.name = $name,
                      p.createdAt = datetime()
        ON MATCH SET p.name = $name,
                     p.updatedAt = datetime()
        RETURN p
        """)
    Person createOrUpdate(
        @Param("personId") String personId,
        @Param("name") String name
    );

    @Query("""
        MATCH (p:Person {id: $personId})
        SET p.name = $name
        REMOVE p:PendingReview
        RETURN p
        """)
    Person updateAndApprove(
        @Param("personId") String personId,
        @Param("name") String name
    );
}
```

In both methods above, `RETURN p` provides the node so Spring Data Neo4j can map it to `Person`. If the query only returns a scalar, map, or projection, the method's return type must match that shape. A query that succeeds in Neo4j Browser can still fail to map properly if `RETURN` does not supply the structure required by the Java type.

Suppose `MovieRepository` has a similar upsert method to store movie nodes:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface MovieRepository extends Neo4jRepository<Movie, String> {

    @Query("""
        MERGE (m:Movie {id: $movieId})
        SET m.title = $title
        RETURN m
        """)
    Movie createOrUpdate(
        @Param("movieId") String movieId,
        @Param("title") String title
    );
}
```

When a use case needs to write both nodes, place the transaction boundary in the service layer so both operations commit or roll back together:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository people;
    private final MovieRepository movies;

    public PersonService(PersonRepository people, MovieRepository movies) {
        this.people = people;
        this.movies = movies;
    }

    @Transactional
    public void updatePersonAndMovie(
        String personId, String personName,
        String movieId, String movieTitle
    ) {
        people.createOrUpdate(personId, personName);
        movies.createOrUpdate(movieId, movieTitle);
    }
}
```

If an operation throws an error and the transaction is marked for rollback, changes within the same transaction will not be committed individually. For reactive applications, use the corresponding reactive APIs and transaction mechanisms.

Always pass input data using parameter binding such as `$personId` and `$name`. Never concatenate user data into Cypher strings. Parameter binding prevents injection and allows the database to reuse query execution plans in many cases. Label names, relationship types, and statement structure must generally be fixed in Cypher; if dynamic selection is needed, design and validate an allowlist of permitted values rather than treating structural identifiers as ordinary parameters.

## 8. Common Pitfalls and How to Avoid Them

| Symptom | Cause | How to handle |
|---|---|---|
| Every run creates extra nodes | Using `CREATE` for data that should be identified by key | Use `MERGE` on a stable key and create a unique constraint |
| The same person appears as multiple nodes | `MERGE` includes frequently changing attributes such as name | Put only the stable key in the pattern; update other attributes with `SET` |
| Duplicate relationships are created | Using `CREATE` for an edge that should exist only once | Use `MERGE` on the relationship after identifying both endpoint nodes |
| Relationship has the wrong direction | Pattern in `MERGE` or `CREATE` swaps source and target nodes | Align direction with `@Relationship(direction = ...)` and the domain model |
| Some properties disappear after an update | Using `SET n = $map` with an incomplete map | Use `+=` for partial updates; only use `=` when replacing all properties |
| Labels are no longer as expected | Using `REMOVE` on the primary label by mistake or confusing it with node deletion | Remove only the intended label; use `DELETE`/`DETACH DELETE` to delete elements |
| Query slows down as data grows | Missing index/constraint, overly broad pattern, or unselective property lookup | Create suitable indexes, inspect `EXPLAIN`/`PROFILE`, and limit returned data |
| Repository fails to map results | `RETURN` does not match the declared entity, DTO, or projection | Check returned columns, aliases, and the Java return type |

When a query does not produce expected results, check step by step which nodes the pattern matches, which properties `MERGE` inspects, which elements `SET` or `REMOVE` modifies, and verify that `RETURN` matches the Java return type. For write queries on real data, check the `MATCH` conditions first and test on staging/test data to avoid accidentally updating many nodes.

## 9. Self-Check

1. If you need to record a new `Person` event every time an event arrives, while ensuring a single unique `Person` per ID, when do you use `CREATE` and when do you use `MERGE`?
2. Why can `MERGE (p:Person {id: $id, name: $name})` create a new node when a person's name changes?
3. When updating with a map containing only `name` and `email`, what is the difference between `SET p = $map` and `SET p += $map`?
4. Does `REMOVE p:Legacy` delete node `p` from Neo4j? Explain which data changes.
5. Why should you create a unique constraint on `Person.id` even if your query already uses `MERGE`?
6. In a Spring Data Neo4j repository, why must the Java return type be compatible with the data in the `RETURN` clause?

Once you understand the meaning of these four clauses, you can deliberately express graph-level data mutations: create new elements with `CREATE`, guarantee a pattern with `MERGE`, modify properties or labels with `SET`, and drop properties or labels with `REMOVE`. This forms the foundation for writing safe, maintainable repository queries tailored to your Neo4j node and relationship model.
