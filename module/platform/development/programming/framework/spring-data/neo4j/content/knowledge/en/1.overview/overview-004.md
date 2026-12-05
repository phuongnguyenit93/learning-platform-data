# Processing Flow from Java Objects to Cypher and Graph Results

In the **Overview** chapter, this lesson traces a data operation from the moment the application creates a Java object until Neo4j persists the graph, and then returns results to the application. With `SPRING_DATA_NEO4J`, Spring Data Neo4j provides the mapping layer between the Java model and the graph model: nodes are represented as entities, edges are represented as relationships, and repositories and Cypher are the two main ways to query data.

This processing flow connects directly to the core skills of the module: relationship modeling, data mapping, transaction management, and query optimization. Understanding each stage helps you know what Spring Data Neo4j handles, what the application decides, and where to inspect when results do not match expectations.

## 1. Looking at the Full Processing Flow

A write operation typically starts in a service with one or more Java objects. The repository receives the object, Spring Data Neo4j reads the mapping metadata, prepares parameterized Cypher statements, and executes them via the Neo4j Java Driver inside a transaction. When reading, query results are converted back into Java entities or projections.

```mermaid
flowchart LR
    A[Service and Java objects] --> B[Repository or Neo4jTemplate]
    B --> C[Entity mapping metadata]
    C --> D[Cypher and parameters]
    D --> E[Neo4j Java Driver]
    E --> F[(Neo4j graph database)]
    F --> G[Result records]
    G --> H[MappingConverter]
    H --> I[Java entity or projection]
```

This diagram illustrates the primary roles; it does not imply that every save generates only a single Cypher statement or a single database round trip. The number of statements and exact Cypher shape depend on the entity, the relationships to persist, the data state, and the Spring Data Neo4j version.

The two directions can be understood as follows:

- **Write:** Java object state is mapped to nodes, properties, and relationships in Neo4j.
- **Read:** Cypher locates parts of the graph; the mapper converts returned records into Java objects matching the declared return type.

## 2. How Do Java Entities Describe Nodes and Relationships?

Neo4j stores data as nodes, relationships, and properties. Spring Data Neo4j uses annotations to describe how these components correspond to Java classes.

For example, a person can act in multiple movies. Each `Person` and `Movie` is a node; the `ACTED_IN` relationship goes from the person to the movie.

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.annotation.Version;

import java.util.HashSet;
import java.util.Set;

@Node("Person")
public class Person {

    @Id
    private String id;

    @Version
    private Long version;

    private String name;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
    private Set<Movie> movies = new HashSet<>();

    // Constructors, getters, and setters are omitted.
}
```

```java
@Node("Movie")
public class Movie {

    @Id
    private String id;

    private String title;

    // Constructors, getters, and setters are omitted.
}
```

Key annotations in the example:

| Annotation | Role |
|---|---|
| `@Node("Person")` | Declares the class as a node entity and specifies its label in Neo4j. If no label is specified, Spring Data Neo4j can derive the primary label from the class name. |
| `@Id` | Marks the identifier property used to identify the node in the persistence model. |
| `@Version` | Supports version checking on updates, detects certain concurrent write conflicts, and helps Spring Data determine an entity's newness state when using application-assigned IDs. |
| `@Relationship` | Declares the edge type and direction corresponding to the Java field. |

In the example, `OUTGOING` means the edge is modeled in the direction `Person` → `Movie`. When designing entities, verify this direction against how data is created and queried in Cypher. Edge direction is part of the graph structure, not merely a Java field name.

The application can assign a stable ID, such as a UUID, before saving. When using self-assigned IDs, choose a consistent strategy for determining whether an entity is new or existing; `@Version` is a common choice. For important data, create a unique constraint in Neo4j on the label and identifier property so the database enforces uniqueness, even under concurrent writes.

If a relationship has its own properties, such as role, join date, or order, it can be modeled with a `@RelationshipProperties` class. This class uses `@TargetNode` to point to the target node and can hold the edge's properties. This approach preserves the true meaning of the graph: information describing the relationship resides on the relationship instead of being misplaced on either node.

## 3. From Repository Call to Cypher Statement

A repository is a familiar entry point into the data layer. A repository can extend `Neo4jRepository` to inherit basic CRUD operations and declare additional query methods.

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import java.util.Optional;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<Person> findByName(String name);
}
```

For `findByName`, Spring Data Neo4j parses the method name and entity metadata to generate an appropriate query. This style is convenient for simple property-based conditions. When you need to explicitly describe paths across multiple node types, group results, perform calculations, or use Cypher-specific features, you can declare the query with `@Query`.

When a service calls `save`, the high-level processing flow unfolds in the following steps:

1. **Receive entity:** the repository receives `Person` along with the related objects represented in the `movies` field.
2. **Read metadata:** Spring Data Neo4j determines labels, ID, properties, relationship type, and edge direction from annotations and mapping metadata.
3. **Prepare statements:** the framework builds Cypher and a parameter set matching the entity state. Data values are passed as parameters rather than concatenated directly into the query string.
4. **Execute:** the Neo4j Java Driver sends the statements to the database within the active transaction.
5. **Receive results:** execution results are mapped back to the entity; database- or framework-managed values, such as version, may be updated on the returned object.

The Cypher snippet below illustrates the semantic intent of saving a person and a related movie. This is a conceptual explanation, **not a guarantee of the exact Cypher string the framework will generate**:

```cypher
MERGE (p:Person {id: $personId})
SET p.name = $personName
MERGE (m:Movie {id: $movieId})
SET m.title = $movieTitle
MERGE (p)-[:ACTED_IN]->(m)
```

`$personId`, `$personName`, `$movieId`, and `$movieTitle` are parameters. Using parameters helps the database reuse execution plans more effectively in many cases and avoids security flaws caused by concatenating input strings into Cypher. `MERGE` in the example represents finding or creating by the specified key; the application still needs appropriate constraints to guarantee uniqueness under concurrent writes.

One thing to note is that `save` operates on the entity graph passed in by the application. When an entity has relationship properties, Spring Data Neo4j must synchronize the mapped relationships according to the entity's state. Therefore, do not load an object containing only a subset of relationships and save it as if it represented the full state if your goal is to preserve all existing edges. Load the required portion of data before updating, or use targeted Cypher for operations that modify only part of the graph.

## 4. From Cypher Back to Entities or Projections

When reading data, a repository can use query derivation or explicitly declared Cypher. The following example uses `@Query` to find a person by ID:

```java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {id: $personId})
        RETURN p
        """)
    Optional<Person> findPersonById(@Param("personId") String personId);
}
```

Neo4j returns a record containing node `p`. Spring Data Neo4j's mapper reads labels and properties to construct `Person`. The query above only returns node `p`; the fact that the node has other edges in the database does not mean all of those edges are automatically populated into the `movies` field. If the result needs to include relationships, the query must return the required graph data in a structure that Spring Data Neo4j can map.

The application does not always need a full entity. For a screen displaying only a person's name and list of movie titles, a projection can be used to return just the needed data:

```java
import java.util.List;

public interface FilmographyView {
    String getPersonName();
    List<String> getMovieTitles();
}
```

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        WHERE p.id = $personId
        RETURN p.name AS personName, collect(m.title) AS movieTitles
        """)
    Optional<FilmographyView> findFilmography(@Param("personId") String personId);
}
```

The aliases `personName` and `movieTitles` match the property names exposed by the projection. The record is converted into the projection instead of instantiating full `Person` and `Movie` entities. This approach reduces the amount of data transferred and mapped when the use case only needs a subset of results.

When writing `@Query`, check three things:

- **Result type:** does it return nodes, relationships, paths, scalars, or columns for a projection?
- **Returned data:** does the query return enough nodes and relationships for the entity to map?
- **Column names:** do the aliases in `RETURN` match the properties of the DTO or projection?

This is an important distinction between writing Cypher that runs cleanly in Neo4j Browser and mapping those results into the right Java types in a repository.

## 5. Transactions Surrounding Data Operations

A single use case often involves multiple operations: saving a new node, updating another node, and creating a relationship connecting them. If these operations must succeed or fail together, place a transaction at the business boundary with `@Transactional`.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class FilmographyService {

    private final PersonRepository people;
    private final MovieRepository movies;

    public FilmographyService(PersonRepository people, MovieRepository movies) {
        this.people = people;
        this.movies = movies;
    }

    @Transactional
    public Person addMovie(Person person, Movie movie) {
        movies.save(movie);
        person.getMovies().add(movie);
        return people.save(person);
    }
}
```

The example assumes `Person` and `Movie` have the corresponding accessor methods. Spring Data Neo4j's transaction manager coordinates with the Neo4j Driver so repository operations within the same transaction share a commit/rollback boundary. If an operation throws an error causing the transaction to roll back, changes belonging to that transaction are not committed individually.

Place transactions around the use case rather than manually opening a transaction for each statement. This keeps business consistency rules in the service layer while avoiding states where a node is created without its required relationship. For reactive applications, use the corresponding reactive transaction model and keep the reactive flow consistent; do not arbitrarily mix imperative and reactive APIs within the same transaction.

## 6. Choosing a Query Strategy and Optimizing Performance

Spring Data Neo4j supports both queries derived from method names and hand-written Cypher. You can choose based on use case complexity:

| Need | Suitable Approach |
|---|---|
| Find entities by a few simple properties | Repository method like `findByName` |
| Traverse multiple node or relationship types by specific pattern | `@Query` with explicit Cypher |
| Return a small set of fields for an API or UI screen | Projection or DTO |
| Perform flexible data operations beyond standard entity CRUD | `Neo4jClient` or `Neo4jTemplate` |

Several principles help make queries and mapping more efficient:

1. **Start from selective criteria.** If searching by ID or business key, ensure that label/property has an appropriate index or unique constraint. This lets Neo4j narrow down the set of nodes to inspect.
2. **Keep queries parameterized.** Pass values via parameter binding; do not concatenate user input directly into Cypher strings.
3. **Return only necessary data.** Use projections, selective `RETURN` clauses, and result limits when appropriate. Avoid loading a large graph region just to display a few fields.
4. **Inspect execution plans.** Use `EXPLAIN` to view the plan and `PROFILE` to measure execution on representative data. `PROFILE` actually runs the query, so weigh the load and side effects before running it in production.
5. **Avoid querying repeatedly per node.** If a screen needs a list of nodes along with related relationships, consider a single query with an appropriate graph pattern instead of issuing additional queries for each item.
6. **Limit result sizes.** For large datasets, use pagination or key-based chunking and avoid collecting all results into application memory.
7. **Measure mapping cost as well.** A query can run fast on the database yet still be slow in the application if it returns too many nodes, relationships, or properties to construct the entity graph.

Optimization is not just about making Cypher run fast. The amount of returned data, number of database calls, entity structure, and cost of converting records into Java objects all affect response time.

## 7. Common Issues Along the Mapping Flow

| Symptom | Cause to Check | How to Address |
|---|---|---|
| Entity loads, but relationship collection is empty | Custom query only returns the root node or does not return sufficient relationship data | Check the `MATCH` and `RETURN` clauses; confirm the query returns the graph parts needed for mapping |
| Edge points in the opposite direction from expected | `direction` in `@Relationship` does not match the data's direction | Compare the annotation with the `(source)-[:REL_TYPE]->(target)` pattern in Cypher |
| Duplicate nodes appear | Unstable IDs, inconsistent new/existing entity detection rules, or missing constraints | Check ID strategy, `@Version`/newness detection, and unique constraints in the database |
| Updating causes some edges to be lost | Saved entity holds only partial relationship state but is treated as the full state | Load the required aggregate before saving, or update edges with clearly scoped Cypher |
| Queries slow down as data grows | Missing indexes, overly broad patterns, returning too much data, or repeated queries | Use `EXPLAIN`/`PROFILE`, narrow patterns, add suitable indexes, and reduce returned data |
| Multiple operations commit only partially | Operations fall outside the same transaction or transaction is not applied as expected | Check `@Transactional` boundaries, transaction manager, and invocation through the Spring proxy |

When investigating issues, trace along the flow in order: check the object before calling the repository, annotation metadata, executed Cypher and parameters, actual data in Neo4j, and finally the returned records and mapped Java objects. This sequential check isolates whether the issue lies in the model, query, transaction, or converter.

## 8. Self-Check Your Understanding

After reading this lesson, try explaining or practicing the following questions:

1. Given a `Person` with a `Set<Movie>` field annotated with `@Relationship`, which annotation determines the edge type and direction?
2. When calling `personRepository.save(person)`, what metadata does Spring Data Neo4j use to prepare Cypher?
3. Why might a `@Query` method returning `p` not populate `Person`'s relationship fields?
4. When a use case needs to save a movie node and link it to a person within the same business operation, where should `@Transactional` be placed and why?
5. If a query is slow, how should you evaluate the execution plan, indexes, number of returned records, and mapping cost together?

Understanding the path from entity to Cypher and from record back to Java is the foundation for using Spring Data Neo4j intentionally. Once you understand this path, designing nodes and relationships, choosing between repositories and Cypher, placing transactions, and optimizing queries will all be grounded in your application's actual data structure.
