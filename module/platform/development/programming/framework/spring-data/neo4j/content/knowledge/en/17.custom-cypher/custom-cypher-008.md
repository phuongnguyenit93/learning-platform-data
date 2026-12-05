# CREATE, MERGE, SET, or DELETE Queries via Repository

Spring Data Neo4j (SDN) provides `Neo4jRepository` for routine CRUD operations. When a business requirement needs precise control over creating nodes, creating relationships, updating properties, or deleting data, you can declare Cypher directly using the `@Query` annotation on a repository method.

The `CREATE`, `MERGE`, `SET`, and `DELETE` clauses let you express graph changes closely aligned with business logic. `CREATE` creates new structures; `MERGE` matches or creates a pattern; `SET` updates properties or labels; `DELETE` removes relationships or nodes. When using them via a repository, pay attention to parameter binding, return types, transactions, safe idempotency, and the effect of queries on mapped entities.

This lesson uses a movie catalog example: `Movie` and `Person` nodes connected by an `ACTED_IN` relationship. Each acting credit stores an additional `role` property on the relationship.

## 1. When Is Custom Cypher Needed in a Repository?

For simple operations, built-in methods such as `save`, `findById`, `deleteById`, or derived queries are usually the right choice. Use `@Query` when the business case requires one or more explicitly controlled Cypher operations, for example:

- Creating a node with specific properties and returning the newly created node.
- Using `MERGE` to upsert by a business key.
- Creating or updating a relationship and its properties in a single statement.
- Updating a few properties without loading the entire aggregate into Java.
- Deleting a specific relationship or deleting a node along with its attached relationships.
- Combining multiple write steps in a single query to reduce round trips to the database.

`@Query` takes a Cypher statement and binds parameters from method arguments. Results are mapped by SDN according to the return type if the query has a `RETURN` clause. For methods that only execute writes and need no result, the return type can be declared as `void`.

## 2. Data Model and Repository

The example uses a business key `code` as the node ID. This code must be stable and unique. We create unique constraints in Neo4j so the database enforces that rule even under concurrent write requests.

```cypher
CREATE CONSTRAINT movie_code_unique IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.code IS UNIQUE;

CREATE CONSTRAINT person_code_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.code IS UNIQUE;
```

`Movie` entity:

```java
import java.util.HashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Movie")
public class Movie {
    @Id
    private String code;

    private String title;
    private Integer releaseYear;

    @Relationship(
        type = "ACTED_IN",
        direction = Relationship.Direction.INCOMING
    )
    private Set<ActingCredit> cast = new HashSet<>();

    protected Movie() {
    }

    public Movie(String code, String title, Integer releaseYear) {
        this.code = code;
        this.title = title;
        this.releaseYear = releaseYear;
    }

    public String getCode() { return code; }
    public String getTitle() { return title; }
    public Integer getReleaseYear() { return releaseYear; }
    public Set<ActingCredit> getCast() { return cast; }
}
```

`Person` entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    @Id
    private String code;

    private String name;

    protected Person() {
    }

    public Person(String code, String name) {
        this.code = code;
        this.name = name;
    }

    public String getCode() { return code; }
    public String getName() { return name; }
}
```

Relationship with properties:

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

    protected ActingCredit() {
    }

    public String getRole() { return role; }
    public Person getActor() { return actor; }
}
```

In this model, the relationship direction is `Person -[:ACTED_IN]-> Movie`. The `cast` collection lives on `Movie`, so it uses `INCOMING`. `role` describes the role in a specific movie and therefore belongs to the relationship rather than being a shared property of `Person` or `Movie`.

The repository declares `@Query` to run the Cypher statements. The examples below can be placed in `MovieRepository`:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface MovieRepository extends Neo4jRepository<Movie, String> {
    // CREATE, MERGE, SET, and DELETE methods are declared in the following sections.
}
```

The repository for `Person` can declare a dedicated upsert:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MERGE (p:Person {code: $code})
        ON CREATE SET p.name = $name
        ON MATCH SET p.name = $name
        RETURN p
        """)
    Person upsertPerson(
        @Param("code") String code,
        @Param("name") String name
    );
}
```

## 3. CREATE — Creating New Nodes or Relationships

`CREATE` always creates a new node or relationship matching the specified pattern. If executed multiple times, Neo4j creates additional data on each run. Therefore, use `CREATE` when the application genuinely intends to create a new entity and already has duplicate-prevention rules.

Example creating a movie:

```java
@Query("""
    CREATE (m:Movie {
        code: $code,
        title: $title,
        releaseYear: $releaseYear
    })
    RETURN m
    """)
Movie createMovie(
    @Param("code") String code,
    @Param("title") String title,
    @Param("releaseYear") Integer releaseYear
);
```

`RETURN m` returns the newly created node so SDN maps it to `Movie`. Parameters `$code`, `$title`, and `$releaseYear` are bound from method arguments. If `code` already exists, the unique constraint causes the operation to fail; the service can translate that error into a business response such as "movie code is already in use".

Creating a new relationship between two existing nodes:

```java
@Query("""
    MATCH (p:Person {code: $personCode})
    MATCH (m:Movie {code: $movieCode})
    CREATE (p)-[r:ACTED_IN {role: $role}]->(m)
    RETURN count(r) AS createdCount
    """)
long createActingCredit(
    @Param("personCode") String personCode,
    @Param("movieCode") String movieCode,
    @Param("role") String role
);
```

If both nodes are found, the query creates the relationship and returns the number of relationships created. If either node does not exist, `MATCH` produces no rows so no relationship is created; the aggregated result is `0`. If business logic requires raising an error when a node is missing, the service must check the return value or perform a separate verification step within the same transaction.

`CREATE` does not check whether a relationship of the same type already exists between two nodes. If the query is retried, duplicate `ACTED_IN` relationships may be created. For retryable operations or duplicate messages, consider `MERGE` in the next section.

## 4. MERGE — Matching or Creating by a Stable Key

`MERGE` searches for a pattern in the graph. If the pattern does not exist yet, Neo4j creates it; if it already exists, Neo4j reuses the matching element. This is the standard tool for performing upserts.

Example creating or updating a movie by `code`:

```java
@Query("""
    MERGE (m:Movie {code: $code})
    ON CREATE SET
        m.title = $title,
        m.releaseYear = $releaseYear,
        m.createdAt = datetime(),
        m.updatedAt = datetime()
    ON MATCH SET
        m.title = $title,
        m.releaseYear = $releaseYear,
        m.updatedAt = datetime()
    RETURN m
    """)
Movie upsertMovie(
    @Param("code") String code,
    @Param("title") String title,
    @Param("releaseYear") Integer releaseYear
);
```

`code` is the stable key used to identify the movie. `ON CREATE SET` runs when a new node is created; `ON MATCH SET` runs when the node already exists. Mutable properties like `title` and `releaseYear` are updated outside the `MERGE` pattern.

Avoid placing all mutable properties inside the `MERGE` pattern:

```cypher
// Unsuitable if title can change.
MERGE (m:Movie {code: $code, title: $title})
RETURN m;
```

`MERGE` matches the entire pattern. If the `code` is the same but the title differs, the pattern will not match the existing node and will create another node. Use the stable identifier in the pattern, then use `ON CREATE SET`, `ON MATCH SET`, or `SET` to update descriptive attributes.

Unique constraints remain necessary. `MERGE` expresses match-or-create semantics, while constraints are the database mechanism enforcing uniqueness under concurrent transactions.

### MERGE Nodes and Relationships in One Operation

Suppose the application receives an event indicating an actor joined a movie. You can match or create both nodes, then match or create the relationship:

```java
@Query("""
    MERGE (p:Person {code: $personCode})
    ON CREATE SET p.name = $personName
    ON MATCH SET p.name = $personName

    MERGE (m:Movie {code: $movieCode})
    ON CREATE SET m.title = $movieTitle

    MERGE (p)-[r:ACTED_IN]->(m)
    ON CREATE SET r.role = $role, r.createdAt = datetime()
    ON MATCH SET r.role = $role, r.updatedAt = datetime()

    RETURN count(r) AS relationshipCount
    """)
long upsertActingCredit(
    @Param("personCode") String personCode,
    @Param("personName") String personName,
    @Param("movieCode") String movieCode,
    @Param("movieTitle") String movieTitle,
    @Param("role") String role
);
```

This example assumes each actor–movie pair has only one `ACTED_IN` relationship. If business rules allow a person to play multiple roles in the same movie with each role needing a separate relationship, introduce a distinguishing key for each acting credit in the model and adjust the `MERGE` pattern accordingly. Do not use a mutable property like `role` as the key if you want to update the role on an existing relationship.

When nodes have already been created by other repository methods, you can simply `MATCH` both nodes and `MERGE` the relationship. For example, this method can be called after `upsertMovie` and `upsertPerson` in the same service transaction:

```java
@Query("""
    MATCH (p:Person {code: $personCode})
    MATCH (m:Movie {code: $movieCode})
    MERGE (p)-[r:ACTED_IN]->(m)
    ON CREATE SET r.role = $role, r.createdAt = datetime()
    ON MATCH SET r.role = $role, r.updatedAt = datetime()
    RETURN count(r) AS relationshipCount
    """)
long linkExistingActor(
    @Param("personCode") String personCode,
    @Param("movieCode") String movieCode,
    @Param("role") String role
);
```

## 5. SET — Updating Properties and Labels

`SET` updates properties on nodes or relationships. For example, changing a movie's title and release year:

```java
@Query("""
    MATCH (m:Movie {code: $code})
    SET m.title = $title,
        m.releaseYear = $releaseYear,
        m.updatedAt = datetime()
    RETURN m
    """)
Optional<Movie> updateMovie(
    @Param("code") String code,
    @Param("title") String title,
    @Param("releaseYear") Integer releaseYear
);
```

If no movie is found, `MATCH` produces no rows and the method returns `Optional.empty()`. The service can translate that case into a "movie not found" error or an appropriate API response. The query only returns the `m` node without `ACTED_IN` relationships; therefore, do not treat this result as a fully loaded aggregate to be saved back for synchronizing the entire graph.

Updating relationship properties also uses `SET`:

```java
@Query("""
    MATCH (p:Person {code: $personCode})-[r:ACTED_IN]->
          (m:Movie {code: $movieCode})
    SET r.role = $role,
        r.updatedAt = datetime()
    RETURN count(r) AS updatedCount
    """)
long updateActingRole(
    @Param("personCode") String personCode,
    @Param("movieCode") String movieCode,
    @Param("role") String role
);
```

Multiple properties can be updated from a parameter map:

```cypher
MATCH (m:Movie {code: $code})
SET m += $properties
RETURN m;
```

Distinguish the two map assignment forms:

- `SET m += $properties` adds or updates keys present in the map while preserving other properties on the node.
- `SET m = $properties` replaces the entire existing property map with the new map. Properties absent from the map are removed.

In Cypher, setting a property to `null` removes that property. Therefore, if the passed map contains keys with `null` values, the update operation may delete those properties. Validate input data before using map updates, especially for PATCH requests that must distinguish omitted fields from fields requested for deletion.

`SET` can also add labels:

```cypher
MATCH (m:Movie {code: $code})
SET m:Featured
RETURN m;
```

This query adds the `Featured` label to the node. If a label belongs to the application's fixed schema, manage it intentionally in the domain model or migrations; do not allow arbitrary input data to act as label or relationship names.

## 6. DELETE — Removing Relationships or Nodes

In a graph, deleting a relationship and deleting a node are distinct operations. You can delete an acting credit while keeping both the actor and the movie:

```java
@Query(value = """
    MATCH (p:Person {code: $personCode})-[r:ACTED_IN]->
          (m:Movie {code: $movieCode})
    DELETE r
    """, delete = true)
void deleteActingCredit(
    @Param("personCode") String personCode,
    @Param("movieCode") String movieCode
);
```

The `delete = true` attribute marks this custom query as an SDN delete query. Cypher's `DELETE r` removes only the matched relationship; the `Person` and `Movie` nodes remain intact.

Neo4j does not allow deleting a node that still has relationships attached using plain `DELETE`. If you want to delete a movie along with every relationship directly attached to it, use `DETACH DELETE`:

```java
@Query(value = """
    MATCH (m:Movie {code: $code})
    DETACH DELETE m
    """, delete = true)
void deleteMovieAndRelationships(@Param("code") String code);
```

`DETACH DELETE m` deletes the movie node and all relationships attached to that node. Nodes on the other side of those relationships, such as `Person`, still remain. This operation has a broader scope than deleting a single relationship, so make sure business rules permit removing all those links.

If you want to delete a node while preserving certain relationships, selectively delete the removable relationships first, verify no relationships remain on the node, and then use `DELETE`. Do not use `DETACH DELETE` simply to bypass errors without understanding its impact on the graph.

## 7. Safe Parameter Binding for Repository Methods

Cypher parameters use the `$parameterName` syntax. Spring Data Neo4j binds values from method arguments; use `@Param` to specify parameter names explicitly when you want readable code that does not depend on compiler parameter-name retention.

```java
@Query("""
    MATCH (m:Movie {code: $code})
    SET m.title = $title
    RETURN m
    """)
Optional<Movie> renameMovie(
    @Param("code") String code,
    @Param("title") String title
);
```

Do not concatenate input strings into Cypher:

```java
// Do not do this.
String cypher = "MATCH (m:Movie {code: '" + code + "'}) RETURN m";
```

String concatenation increases Cypher injection risk and makes queries harder to reuse and control. Use parameter binding for values. Labels and relationship types cannot be bound like ordinary property values; keep them static in queries or use controlled literal mechanisms with an allowlist if dynamic names are genuinely required.

## 8. Transactions Across Multiple Write Statements

A business operation may span multiple queries: creating a movie, matching or creating an actor, and then linking the relationship. If one step fails, the entire set of changes may need to roll back so the graph is not left in a half-updated state. Place the transaction boundary at the service layer:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MovieCatalogService {
    private final MovieRepository movieRepository;
    private final PersonRepository personRepository;

    public MovieCatalogService(
            MovieRepository movieRepository,
            PersonRepository personRepository) {
        this.movieRepository = movieRepository;
        this.personRepository = personRepository;
    }

    @Transactional
    public void registerMovieWithActor(
            String movieCode,
            String title,
            Integer releaseYear,
            String personCode,
            String personName,
            String role) {

        movieRepository.upsertMovie(movieCode, title, releaseYear);
        personRepository.upsertPerson(personCode, personName);
        movieRepository.linkExistingActor(personCode, movieCode, role);
    }
}
```

This example illustrates a transaction spanning multiple repository methods. `PersonRepository.upsertPerson` was declared in the model section; `MovieRepository.linkExistingActor` is the method that uses `MATCH` on two existing nodes and `MERGE` on the relationship. When all calls participate in the same Neo4j transaction manager, an error in the service method rolls back all changes in that transaction according to Spring's rollback rules.

Never mark a write method with `@Transactional(readOnly = true)`. SDN does not parse custom Cypher to automatically detect whether a query performs writes; a custom query might contain `MERGE` or a side-effecting procedure. For read-only queries, declare read-only explicitly on the corresponding method or service.

You do not need Spring Data JPA's `@Modifying` annotation on Spring Data Neo4j Cypher methods. For custom delete methods, SDN provides the `delete` attribute on `@Query`; the rest is expressed through the Cypher statement itself.

## 9. Understanding Return Values and Entity State

When a custom query returns nodes or relationships, aliases and record structure must fit the target Java return type.

| Query result | Appropriate method type | Meaning |
|---|---|---|
| `RETURN m` with a `Movie` node | `Movie` or `Optional<Movie>` | Maps the node into an entity |
| `RETURN count(r) AS updatedCount` | `long` or `Long` | Returns an aggregated value |
| Write query with no `RETURN` | `void` | Only cares that the operation completed |
| `RETURN m, collect(r), collect(p)` | Root entity with relationship mapping | Returns one record for the root along with related relationships and nodes |

If you want SDN to map a `Movie` together with its cast list, avoid returning a separate row per actor because multiple records sharing the same root node can yield duplicate results or fail to map the graph as intended. Collect relationships and related nodes into a single record:

```cypher
MATCH (m:Movie {code: $code})
OPTIONAL MATCH (m)<-[r:ACTED_IN]-(p:Person)
RETURN m, collect(r), collect(p);
```

For write queries returning an entity, return the node to be mapped. If you only need a count or status, return a scalar or projection instead of loading the entire graph.

A custom Cypher query that modifies the database does not automatically update Java objects loaded earlier. If you need fresh state after a write, re-read the entity via the repository or return the required data directly from the query. Avoid taking a partially loaded entity and saving it back as if it represented the whole graph; saving an aggregate may synchronize relationships according to the mapped model and lose relationships that the earlier query never loaded.

## 10. How Do CREATE, MERGE, SET, and DELETE Differ?

| Clause | Behavior | When to Use | Risks to Control |
|---|---|---|---|
| `CREATE` | Always creates a new node/relationship | Creating new entities or relationships on explicit demand | Re-running can create duplicate data |
| `MERGE` | Matches a pattern or creates it if absent | Upserting by a stable key, handling retried events | Wrong match pattern or missing unique constraint can create unwanted records |
| `SET` | Assigns properties or labels | Updating existing nodes/relationships | Setting `null` removes properties; `SET n = map` replaces the entire property map |
| `DELETE` | Deletes a relationship or a node without relationships | Removing specific links or already-detached nodes | Deleting a node that still has relationships fails |
| `DETACH DELETE` | Deletes a node and all directly attached relationships | Deleting a node under a policy that removes all links | Can delete more relationships than intended |

A write workflow can combine multiple clauses: `MERGE` matches or creates nodes, `SET` updates properties, `MERGE` creates relationships, and `DELETE` removes obsolete links. Write queries so that match keys, update scope, and deletion scope are all explicit.

## 11. Verifying Queries After Execution

After each write operation, you can verify the data directly in Neo4j Browser or Cypher Shell.

Check the movie:

```cypher
MATCH (m:Movie {code: $code})
RETURN m.code, m.title, m.releaseYear, m.createdAt, m.updatedAt;
```

Check the acting credit:

```cypher
MATCH (p:Person {code: $personCode})-[r:ACTED_IN]->
      (m:Movie {code: $movieCode})
RETURN p.name AS actor, r.role AS role, m.title AS movie;
```

Check remaining relationships on the movie:

```cypher
MATCH (m:Movie {code: $code})
OPTIONAL MATCH (p:Person)-[r:ACTED_IN]->(m)
RETURN count(r) AS actingCreditCount;
```

Check that the node was deleted:

```cypher
MATCH (m:Movie {code: $code})
RETURN count(m) AS remainingMovies;
```

If `remainingMovies` is `0`, no movie node with that code remains. After `DETACH DELETE`, you can inspect `Person` nodes to confirm the nodes on the opposite end remain intact if required by business rules.

## 12. Common Pitfalls and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Retrying API creates duplicate identical nodes | Using `CREATE` for a retryable operation | Use `MERGE` on a stable key and add a unique constraint |
| `MERGE` still creates another node when title changes | Including descriptive properties in the `MERGE` pattern | `MERGE` only on stable ID/key; update title with `SET` |
| Query does not create relationship | One of the two `MATCH` clauses found no node | Check node codes, database, and match results |
| Update wipes out other properties | Using `SET n = $map` instead of `SET n += $map` | Choose the right map-update semantics and filter null keys |
| Cannot delete node | Node still has attached relationships | Delete required relationships first or use `DETACH DELETE` if business rules permit |
| Java entity does not reflect new data | Object was loaded before custom Cypher write | Re-read entity or return fresh results from the query |
| Entity result has duplicate root nodes | Query returns multiple records for the same root | Use `collect(relationship)` and `collect(node)` to return one record per root |
| Query fails on duplicate code under concurrent writes | Missing unique constraint or unhandled constraint violation | Create constraint and handle conflicts according to business rules |

## 13. Write Query Design Checklist

Before adding a Cypher write method to a repository, clarify the following points:

1. Identify the nodes or relationships to modify and the keys used to locate them.
2. Choose `CREATE` when always creating new items; choose `MERGE` when matching or creating by a stable pattern.
3. Add unique constraints for business keys to enforce uniqueness at the database level.
4. Pass input values via named parameters rather than concatenating Cypher strings.
5. Use `SET` to update properties; decide explicitly whether to merge into or replace the entire property map.
6. Use `DELETE` for specific relationships and only use `DETACH DELETE` when deleting all links of a node is acceptable.
7. Choose the return type: entity, projection, scalar, or `void`.
8. Place transactions in the service layer when a business flow requires multiple atomic write operations.
9. Verify queries with integration tests, covering missing nodes, retried requests, and duplicate data.
10. Re-read the graph after the operation to verify only the intended nodes, relationships, and properties changed.

## 14. Self-Check

1. What is the difference between `CREATE` and `MERGE` when a request can be retried?
2. Why can `MERGE (m:Movie {code: $code, title: $title})` create a new node when the title changes?
3. What extra protection does a unique constraint provide when concurrent transactions upsert the same node?
4. What is the difference between `SET m += $properties` and `SET m = $properties`?
5. Why can assigning `null` to a property in Cypher cause data to disappear?
6. When should you use `DELETE r` versus `DETACH DELETE m`?
7. What does `@Query(delete = true)` mean for a custom delete method in SDN?
8. Why should a query mapping a root entity with multiple relationships collect nodes and relationships into a single record?
9. Why is `@Transactional` needed on a service method when a business flow calls multiple repository write methods?

## References

- [Spring Data Neo4j — Custom Queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j — `@Query` API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/query/Query.html)
- [Spring Data Neo4j — FAQ: Transactions and read-only queries](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
