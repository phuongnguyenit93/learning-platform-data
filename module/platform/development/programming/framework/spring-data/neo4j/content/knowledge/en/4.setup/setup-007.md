# Performing a Full CRUD Cycle and Verifying Data in Neo4j Query Tools

Once the Spring Boot application can connect to Neo4j, the next step is performing a full CRUD cycle: Create, Read, Update, and Delete. Spring Data Neo4j provides repositories to work with node entities, map relationships, and run Cypher. Neo4j Browser or Cypher Shell lets you inspect graph state directly, allowing you to compare what the application returns against what is actually persisted in the database.

This lesson uses a movie catalog example. Each movie has a business code, title, and release year. A movie can link to multiple actors via the `ACTED_IN` relationship; the relationship stores the character name. Through this example, we will perform CRUD for nodes and relationships, then use Cypher to verify each change.

## 1. The CRUD Flow with Spring Data Neo4j

With Spring Data Neo4j (SDN), a CRUD flow typically passes through these components:

1. Java entities describe the nodes and relationships to be mapped.
2. Repositories extending `Neo4jRepository` provide save, query, and delete operations.
3. Services combine multiple operations inside a single transaction when a business workflow requires atomicity.
4. Neo4j Java Driver sends statements to the database and SDN maps the results into entities or projections.
5. Neo4j Browser or Cypher Shell queries directly to verify nodes, relationships, and properties.

CRUD does not apply only to nodes. In a graph model, relationships can also be created, read, have their properties updated, and be deleted. When a relationship carries business data, such as an actor's role in a movie, you need to verify both endpoint nodes as well as the properties on the relationship.

## 2. Declaring Entities and Repositories

This example uses `Movie` and `Person` as nodes. SDN assigns a value to the `id` field via `@GeneratedValue`; this is the persistence identifier. The application also includes `code` as a stable business key for lookups and exchanging data with external systems. A uniqueness constraint in Neo4j protects `code` from duplicates.

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

import java.util.HashSet;
import java.util.Set;

@Node("Movie")
public class Movie {
    @Id
    @GeneratedValue
    private Long id;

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

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getTitle() { return title; }
    public Integer getReleaseYear() { return releaseYear; }
    public Set<ActingCredit> getCast() { return cast; }

    public void setTitle(String title) { this.title = title; }
    public void setReleaseYear(Integer releaseYear) {
        this.releaseYear = releaseYear;
    }
}

@Node("Person")
public class Person {
    @Id
    @GeneratedValue
    private Long id;

    private String code;
    private String name;

    protected Person() {
    }

    public Person(String code, String name) {
        this.code = code;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getName() { return name; }
}

@RelationshipProperties
public class ActingCredit {
    @RelationshipId
    private Long id;

    private String character;

    @TargetNode
    private Person actor;

    protected ActingCredit() {
    }

    public ActingCredit(Person actor, String character) {
        this.actor = actor;
        this.character = character;
    }

    public Person getActor() { return actor; }
    public String getCharacter() { return character; }
    public void setCharacter(String character) {
        this.character = character;
    }
}
```

These classes illustrate the same domain model together; in a Java project, place each top-level class (`Movie`, `Person`, `ActingCredit`) in its own corresponding file. Auxiliary getters, setters, and constructors are kept brief to focus on mapping.

In this example, the relationship is directed from `Person` to `Movie`, so the `cast` collection declared on `Movie` uses `INCOMING`. `ActingCredit` stores the `character` property of the acting credit, and `@TargetNode` points to the actor node. `@RelationshipId` is the internal relationship identifier mapped by SDN; do not use it as a business key.

Repositories whose ID type matches the `@Id` field:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import java.util.List;
import java.util.Optional;

public interface MovieRepository
        extends Neo4jRepository<Movie, Long> {
    Optional<Movie> findByCode(String code);
    List<Movie> findByReleaseYearGreaterThanEqual(Integer year);
}

public interface PersonRepository
        extends Neo4jRepository<Person, Long> {
    Optional<Person> findByCode(String code);
}
```

`Neo4jRepository<Movie, Long>` provides built-in methods such as `save`, `findById`, `findAll`, `existsById`, `count`, `delete`, and `deleteById`. `findByCode` and `findByReleaseYearGreaterThanEqual` illustrate query derivation: SDN builds queries from method names and entity properties.

Create constraints for the business keys before loading data:

```cypher
CREATE CONSTRAINT movie_code_unique IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.code IS UNIQUE;

CREATE CONSTRAINT person_code_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.code IS UNIQUE;
```

`id` is generated automatically by SDN for managing entities; `code` is an application-supplied property with business meaning. Do not use Neo4j's internal ID as a long-lived public identifier in APIs or external systems.

## 3. Create — Creating New Nodes

Create a movie by instantiating the entity and calling `save`:

```java
Movie movie = new Movie("MOV-001", "The Matrix", 1999);
Movie saved = movieRepository.save(movie);

System.out.println(saved.getId());
System.out.println(saved.getCode());
```

Because the new entity does not yet have a generated `id`, SDN creates a `Movie` node and returns an entity with the assigned identifier. Use the returned object to read the ID or any values updated during persistence.

Create an actor:

```java
Person actor = new Person("PER-001", "Keanu Reeves");
Person savedActor = personRepository.save(actor);
```

If create requests may be sent repeatedly, the constraint on `code` prevents two `Movie` nodes from sharing the same code. The application should handle constraint violation errors according to business rules, such as returning a duplicate-code error or fetching the existing record. Do not rely solely on calling `findByCode` before `save` as an absolute deduplication mechanism, because two concurrent requests can still both pass the check.

You can wrap creation in a service:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MovieService {
    private final MovieRepository movieRepository;

    public MovieService(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional
    public Movie createMovie(String code, String title, int releaseYear) {
        Movie movie = new Movie(code, title, releaseYear);
        return movieRepository.save(movie);
    }
}
```

A single `save` call already runs inside a repository-managed transaction. Placing `@Transactional` on the service is especially useful when a business operation involves multiple node and relationship saves that must commit or roll back together.

## 4. Read — Reading and Querying Nodes

Read by ID:

```java
Movie movie = movieRepository.findById(movieId)
    .orElseThrow(() -> new IllegalArgumentException("Movie not found"));
```

Read by business code:

```java
Movie movie = movieRepository.findByCode("MOV-001")
    .orElseThrow(() -> new IllegalArgumentException("Movie not found"));
```

Read a list of movies from a given year onward:

```java
List<Movie> recentMovies =
    movieRepository.findByReleaseYearGreaterThanEqual(2020);
```

These methods return entities mapped by SDN. If a screen only needs a few properties, consider a projection or an explicit Cypher query to limit the returned data. When reading relationships, results depend on the query and configured mapping depth; if you need a specific set of relationships, write a query that states the graph pattern explicitly.

Example projection for reading a movie's cast:

```java
public interface CastMemberView {
    String getActor();
    String getCharacter();
}
```

Add the following query method to the `MovieRepository` declared above:

```java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (m:Movie {code: $code})<-[r:ACTED_IN]-(p:Person)
    RETURN p.name AS actor,
           r.character AS character
    ORDER BY actor
    """)
List<CastMemberView> findCastByCode(@Param("code") String code);
```

Aliases in `RETURN` must match the projection's getter names. This query returns only actor names and character names instead of entire nodes and relationships.

## 5. Update — Updating Node Properties

For standard updates, load the current entity, modify its properties, and call `save`:

```java
Movie movie = movieRepository.findByCode("MOV-001")
    .orElseThrow(() -> new IllegalArgumentException("Movie not found"));

movie.setTitle("The Matrix — Remastered");
movie.setReleaseYear(1999);

Movie updated = movieRepository.save(movie);
```

Because the entity was loaded from the database and has an ID, SDN recognizes which node to update. Only modify the intended business properties; avoid constructing a new entity with an old ID and accidentally overwriting unloaded properties or relationships.

When updating multiple related pieces of data, use a service-level transaction:

```java
@Transactional
public Movie renameMovie(String code, String newTitle) {
    Movie movie = movieRepository.findByCode(code)
        .orElseThrow(() -> new IllegalArgumentException("Movie not found"));
    movie.setTitle(newTitle);
    return movieRepository.save(movie);
}
```

If multiple requests can update the same node concurrently, consider optimistic locking with a `@Version` property to detect conflicts. When a conflict occurs, the application should reload the data and decide whether to merge or return an error; do not overwrite automatically without a policy.

## 6. CRUD for Relationships

The `Person` and `Movie` nodes already exist. To create an `ACTED_IN` relationship, load both entities and add an `ActingCredit` to `Movie`'s collection:

```java
Movie movie = movieRepository.findByCode("MOV-001")
    .orElseThrow(() -> new IllegalArgumentException("Movie not found"));
Person actor = personRepository.findByCode("PER-001")
    .orElseThrow(() -> new IllegalArgumentException("Person not found"));

movie.getCast().add(new ActingCredit(actor, "Neo"));
movieRepository.save(movie);
```

Because `cast` is a mapped relationship on the `Movie` entity, saving the aggregate persists the relationship change according to that mapping. For a workflow that finds two nodes and connects them, wrap the operations in a single service transaction to avoid partial states.

Read relationships via a Cypher query or the `findCastByCode` projection method shown in the Read section. To inspect directly in Neo4j Browser:

```cypher
MATCH (p:Person)-[r:ACTED_IN]->(m:Movie)
WHERE m.code = 'MOV-001'
RETURN p.code AS personCode,
       p.name AS actor,
       r.character AS character,
       m.code AS movieCode,
       m.title AS movie
ORDER BY actor;
```

Update a relationship property by modifying the loaded `ActingCredit` object and saving the aggregate again:

```java
ActingCredit credit = movie.getCast().stream()
    .filter(item -> item.getActor().getCode().equals("PER-001"))
    .findFirst()
    .orElseThrow(() -> new IllegalArgumentException("Casting not found"));

credit.setCharacter("Thomas Anderson");
movieRepository.save(movie);
```

This example assumes each person–movie pair has at most one `ACTED_IN` entry in the collection. If business rules allow multiple appearances or multiple roles between the same two nodes, define a dedicated business key for each credit to pick the exact relationship to modify.

Delete a relationship by removing the casting entry from the managed collection and saving the aggregate:

```java
movie.getCast().removeIf(
    item -> item.getActor().getCode().equals("PER-001")
);
movieRepository.save(movie);
```

This operation removes only the relationship from the graph; the `Person` node still exists and can continue participating in other movies. If a relationship is not mapped in the aggregate or you need to update a large volume of relationships, use dedicated Cypher to precisely control the scope of changes.

## 7. Delete — Deleting Nodes and Understanding Relationship Impact

Delete a movie by ID:

```java
movieRepository.deleteById(movieId);
```

Or delete a loaded entity:

```java
Movie movie = movieRepository.findByCode("MOV-001")
    .orElseThrow(() -> new IllegalArgumentException("Movie not found"));
movieRepository.delete(movie);
```

In a graph, a node may be connected to many other nodes. Neo4j does not allow `DELETE` on a node that still has attached relationships. The Cypher `DETACH DELETE` command deletes the node together with all relationships directly attached to it; the nodes on the other ends remain intact. In the movie example, deleting `Movie` does not delete the `Person` nodes who acted in it.

You can inspect this effect with Cypher in a test environment:

```cypher
MATCH (m:Movie {code: 'MOV-001'})
DETACH DELETE m;
```

`DETACH DELETE` is a destructive operation. Before using it in business logic, determine exactly which relationships will be removed and whether history needs to be preserved or references checked. If history must be retained, consider transitioning the movie's status to `ARCHIVED` instead of deleting the node. When deleting via a repository, understand the mapping and deletion behavior of your SDN version; if you need to enforce specific deletion rules, make them explicit in queries/services and test on sample data.

After deleting, verify:

```cypher
MATCH (m:Movie {code: 'MOV-001'})
RETURN count(m) AS remainingMovies;
```

A result of `remainingMovies = 0` indicates no movie node with that code remains. To verify the actor still exists:

```cypher
MATCH (p:Person {code: 'PER-001'})
RETURN p.code, p.name;
```

## 8. Verifying Data in Neo4j Browser

Neo4j Browser is a tool for running Cypher and displaying results as tables or graphs. In a local development environment, open the configured HTTP URL for Neo4j Browser, sign in to the right database, and run verification queries. Browser usually uses HTTP port `7474`; the Spring Data Neo4j application still connects over Bolt, typically on `7687`.

**Check Movie nodes:**

```cypher
MATCH (m:Movie)
RETURN m.code AS code,
       m.title AS title,
       m.releaseYear AS releaseYear
ORDER BY code;
```

**Check Person nodes:**

```cypher
MATCH (p:Person)
RETURN p.code AS code, p.name AS name
ORDER BY code;
```

**Check relationships and properties:**

```cypher
MATCH (p:Person)-[r:ACTED_IN]->(m:Movie)
RETURN p, r, m;
```

The last query returns both nodes and the relationship, so Browser can visualize the graph. You can switch to Table view to inspect every property and compare it against what the service returned.

**Count nodes and relationships:**

```cypher
MATCH (m:Movie)
RETURN count(m) AS movieCount;

MATCH ()-[r:ACTED_IN]->()
RETURN count(r) AS actingCreditCount;
```

When running verification queries after each CRUD step, filter by `code` rather than matching the entire dataset. This prevents confusion when the database holds data from previous runs.

## 9. Verifying with Cypher Shell

Cypher Shell is a command-line tool for sending Cypher directly to a Bolt endpoint. Example connecting to a local database:

```bash
cypher-shell -a bolt://localhost:7687 -u neo4j
```

Enter the password when prompted, then run the query:

```cypher
MATCH (m:Movie {code: 'MOV-001'})
RETURN m.code, m.title, m.releaseYear;
```

Cypher Shell is useful in headless environments or when saving a set of verification queries into deployment workflows. Never pass real passwords in command-line flags or committed scripts; prefer interactive prompts or runtime environment secrets.

## 10. Full End-to-End CRUD Verification Workflow

A manual test scenario can follow this sequence:

1. **Prepare:** create unique constraints for `Movie.code` and `Person.code`; confirm the application and Browser point to the same database.
2. **Create:** call the service to create `Movie(code = "MOV-001", title = "The Matrix", releaseYear = 1999)` and save `Person(code = "PER-001", name = "Keanu Reeves")`.
3. **Verify create:** run `MATCH` by each `code` in Browser and confirm only one node exists per code.
4. **Read:** call `findByCode("MOV-001")`, inspect the title and release year, and compare with Cypher output.
5. **Create relationship:** add an `ActingCredit` with character `Neo`, save `Movie`, then query `(Person)-[:ACTED_IN]->(Movie)` to verify.
6. **Update:** change the movie title or character name, save again, and run a verification query to see the new value.
7. **Delete relationship:** remove the casting entry from the collection, save the aggregate, and verify the relationship is gone while both nodes still exist.
8. **Delete node:** delete the test movie, then check the remaining movie node count and verify the actor node still exists.

If any step fails, record which operation ran and the current state in the database before retrying. `save` and `MERGE` can be designed to be safely repeatable by business key, but a creation call does not automatically become idempotent if each run generates a different code.

## 11. Common Mistakes When Performing CRUD

| Symptom | Possible Cause | How to Check or Fix |
|---|---|---|
| `findByCode` returns no result | Wrong code, wrong database, or node not committed | Check `spring.data.neo4j.database`, `code`, and query in Browser |
| Duplicate nodes created | Missing unique constraint or each creation uses a new code | Create constraints and use stable business keys |
| `save` unexpectedly creates a new node | A brand-new entity was instantiated or ID was not preserved | Load the existing entity before updating; check `@Id` field |
| Relationship missing after save | Wrong relationship direction or collection mapping, or target node not managed properly | Check `@Relationship`, `direction`, `@TargetNode`, and direct Cypher |
| Projection returns null | Aliases in `RETURN` do not match getters or property does not exist | Match returned column aliases to projection methods and check data |
| Deleting node reports remaining relationships | Node still has attached edges | Identify which relationships to keep/remove; define explicit deletion rules, consider `DETACH DELETE` |
| Browser does not show recently saved data | Browser and application are connected to different databases or transaction not committed | Verify the active database and transaction boundaries |

## 12. Self-Check

1. What does `Neo4jRepository<Movie, Long>` tell you about the entity and its identifier type?
2. Why does the example use both an auto-generated `id` and a business `code`?
3. When should `@Transactional` be placed on a service instead of relying only on repository transactions?
4. Why is `character` stored on the `ACTED_IN` relationship?
5. How do you verify that a title update in the application was persisted to Neo4j?
6. How does `DETACH DELETE` affect the target node and the nodes at the other end of its relationships?
7. If a repository returns a movie but the cast projection is empty, in what order would you check the mapping and Cypher?
