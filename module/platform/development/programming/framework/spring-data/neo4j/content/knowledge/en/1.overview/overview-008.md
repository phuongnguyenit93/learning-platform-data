# Learning Path and Movie–Actor Dataset Used Throughout the Documentation

Spring Data Neo4j is part of the Spring Data ecosystem, helping Java applications map an object model to a Neo4j graph. Rather than working only with rows and foreign keys, we model data using **nodes**, **relationships**, and their properties; then we use repositories, Cypher, and transactions to read, write, and maintain data.

The documentation in the **SPRING_DATA_NEO4J** module progresses from graph design to implementing the data layer in a Spring application. The movie–actor dataset is used throughout so concepts stay grounded in the same business domain. When learning about repositories, relationship properties, or Cypher queries, we can extend that same graph instead of having to learn an entirely new example.

## 1. Expected Outcomes

After completing the learning path, you should be able to:

- Identify which entities should be nodes, which links should be relationships, and which properties belong on each component.
- Map nodes and relationships to Java classes using Spring Data Neo4j annotations.
- Use repositories to perform common data operations, while writing Cypher queries when explicit control over query structure is needed.
- Choose appropriate transaction boundaries for a business flow consisting of multiple read and write operations.
- Read execution plans, use indexes, and limit the amount of loaded data to improve performance.

These skills are interconnected. The graph model determines how mapping works; mapping affects what repositories return; queries and transactions govern runtime behavior; and measuring and optimizing keep the data layer stable as data grows.

## 2. Graph Data Thinking

Neo4j stores data as a graph. The two fundamental building blocks are:

- **Node** represents an object or entity, such as a person or a movie. A node can carry one or more labels and properties.
- **Relationship** represents a directed link between two nodes. A relationship has a type and can also carry its own properties.

In the movie–actor example, `Person` and `Movie` are two node types. A person acting in a movie is represented by an `ACTED_IN` relationship; a person directing a movie is represented by `DIRECTED`.

```mermaid
flowchart LR
    P1[Person: Keanu Reeves] -->|ACTED_IN, roles: Neo| M1[Movie: The Matrix]
    P2[Person: Carrie-Anne Moss] -->|ACTED_IN, roles: Trinity| M1
    P3[Person: Lana Wachowski] -->|DIRECTED| M1
    P1 -->|ACTED_IN, roles: John Wick| M2[Movie: John Wick]
```

Relationship direction is part of the model. In the graph above, `ACTED_IN` goes from `Person` to `Movie`. When querying, Cypher can traverse in this direction, the reverse direction, or ignore direction if the business logic allows it. Choosing a consistent direction makes diagrams easier to read and keeps the development team aligned on how data is interpreted.

A relationship can hold information that only has meaning within that specific connection. For example, `roles` is the list of roles an actor played in a movie. This property belongs on `ACTED_IN`, because the same person can play different roles in different movies. If `roles` were placed directly on the `Person` node, we would not know which role belonged to which movie.

## 3. The Movie–Actor Dataset

The illustrative dataset uses two labels and the following relationship types:

| Element | Typical Properties | Meaning |
|---|---|---|
| `Person` | `name`, `born` | A person involved in film production, such as an actor or director |
| `Movie` | `title`, `released` | A movie and its release year |
| `ACTED_IN` | `roles` | A person acting in a movie and the role names |
| `DIRECTED` | — | A person directing a movie |

In the learning examples, `Person.name` is used as a unique key for a person; the pair `Movie.title` and `Movie.released` identifies a movie. This is a convention of the sample dataset. Real applications must choose business keys suited to their data sources and identification rules.

### 3.1. Creating Constraints and Sample Data

The following commands create unique constraints and insert data using `MERGE`. The data creation commands can be re-run without creating duplicate nodes or relationships for the chosen keys.

```cypher
CREATE CONSTRAINT person_name_unique IF NOT EXISTS
FOR (p:Person) REQUIRE p.name IS UNIQUE;

CREATE CONSTRAINT movie_identity_unique IF NOT EXISTS
FOR (m:Movie) REQUIRE (m.title, m.released) IS UNIQUE;

MERGE (keanu:Person {name: 'Keanu Reeves'})
SET keanu.born = 1964
MERGE (carrie:Person {name: 'Carrie-Anne Moss'})
SET carrie.born = 1967
MERGE (lana:Person {name: 'Lana Wachowski'})
MERGE (chad:Person {name: 'Chad Stahelski'})

MERGE (matrix:Movie {title: 'The Matrix', released: 1999})
MERGE (johnWick:Movie {title: 'John Wick', released: 2014})

MERGE (keanu)-[matrixCredit:ACTED_IN]->(matrix)
SET matrixCredit.roles = ['Neo']
MERGE (carrie)-[carrieCredit:ACTED_IN]->(matrix)
SET carrieCredit.roles = ['Trinity']
MERGE (lana)-[:DIRECTED]->(matrix)

MERGE (keanu)-[wickCredit:ACTED_IN]->(johnWick)
SET wickCredit.roles = ['John Wick']
MERGE (chad)-[:DIRECTED]->(johnWick);
```

Unique constraints help Neo4j protect the chosen keys and support property-based lookups. `MERGE` finds or creates a node/relationship pattern; `SET` updates properties on that result. In real systems, clearly define which keys are unique, handle missing or invalid input data, and account for cases where one person may have multiple display names.

### 3.2. Reading Data with Cypher

The following query finds movies featuring the actor named Keanu Reeves:

```cypher
MATCH (p:Person {name: $actorName})-[credit:ACTED_IN]->(m:Movie)
RETURN m.title AS title,
       m.released AS released,
       credit.roles AS roles
ORDER BY released;
```

`$actorName` is a query parameter. Passing values through parameters allows query reuse and avoids concatenating input data directly into Cypher strings. The result returns both movie details and properties on the relationship, showing the person's roles in each movie.

Another query can find the actors of a movie:

```cypher
MATCH (p:Person)-[credit:ACTED_IN]->(m:Movie {title: $title})
RETURN p.name AS actor, credit.roles AS roles
ORDER BY actor;
```

Both queries use the same graph but start from different nodes. This is a key strength of the graph model: business questions are often expressed by traversing meaningful connections rather than manually joining multiple intermediate tables.

## 4. Mapping the Graph to Java

Spring Data Neo4j provides annotations to describe how Java classes correspond to nodes and relationships. The condensed example below illustrates `Person`, `Movie`, and role information. Constructors, getters, and setters are omitted to focus on mapping.

```java
@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
    private Integer born;

    @Relationship(type = "ACTED_IN", direction = Direction.OUTGOING)
    private List<ActingCredit> actingCredits = new ArrayList<>();
}

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;
    private Integer released;
}

@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    private List<String> roles;

    @TargetNode
    private Movie movie;
}
```

The main annotations play the following roles:

- `@Node` declares the label of the node represented by the class.
- `@Id` marks the entity's identifier field; `@GeneratedValue` instructs Spring Data Neo4j to generate identifier values using the configured mechanism.
- `@Relationship` declares the type and direction of the relationship mapped to the field.
- `@RelationshipProperties` marks a class describing a relationship with its own properties.
- `@TargetNode` points to the node at the other end of the relationship.
- `@RelationshipId` marks the internal identifier of the relationship in the mapping model.

The example uses auto-generated internal identifiers to keep the lesson simple. Neo4j internal IDs should not be treated by default as stable business identifiers for public exposure in APIs or storage in external systems. For real applications, consider business keys or explicitly managed UUIDs.

If you only need a person's list of movies, the model can use a relationship field pointing directly to `Movie`. When you need to read or write `roles`, the relationship must be represented by a properties class like `ActingCredit`; otherwise, information residing on the relationship cannot be fully represented in the Java model.

## 5. Learning Path in the Module

Follow the sequence below. Each stage adds a capability while continuing to build on the movie–actor dataset.

| Stage | Content | Practice with the Dataset |
|---|---|---|
| 1. Graph fundamentals and Cypher | Nodes, labels, relationships, properties, relationship directions, `MATCH`, `MERGE`, `CREATE`, `RETURN` | Create `Person`, `Movie`, `ACTED_IN`, `DIRECTED`; query movies by actor and actors by movie |
| 2. Entity modeling | `@Node`, `@Id`, `@GeneratedValue`, `@Relationship`, data types, and identifiers | Map `Person` and `Movie`; choose consistent relationship directions |
| 3. Repositories | `Neo4jRepository`, CRUD, queries derived from method names, pagination when appropriate | Create repositories for movies and people; find movies by title, release year, or participant |
| 4. Custom Cypher | `@Query`, query parameters, entity and projection results | Write queries to find movies by actor, aggregate movie counts, or return screen-ready data |
| 5. Relationship properties | `@RelationshipProperties`, `@TargetNode`, mapping edge properties | Read and update `roles` on `ACTED_IN`; distinguish person properties from properties of participating in a movie |
| 6. Transactions and service layer | `@Transactional`, transaction boundaries, coordinating multiple repository operations | Build a business operation adding a movie and related credits within a single transaction |
| 7. Querying and performance | Constraints, indexes, projections, result limits, `EXPLAIN`, `PROFILE` | Inspect query plans for movies by actor; avoid unbounded graph traversal and loading unnecessary data |
| 8. Testing and refinement | Integration testing with Neo4j, test data, verifying transaction behavior | Verify repositories, Cypher, and relationships after writes; confirm data matches business expectations |

This sequence avoids learning annotations in isolation. Before mapping a property, understand the corresponding node or relationship in the graph; before optimizing a query, identify the business question and the data the application actually needs.

## 6. Repositories, Cypher, and Transactions in the Application

A repository is a convenient starting point for common data operations. For example, a repository for `Movie` can be declared as follows:

```java
public interface MovieRepository extends Neo4jRepository<Movie, Long> {

    Optional<Movie> findByTitleAndReleased(String title, Integer released);

    @Query("MATCH (p:Person {name: $actorName})-[:ACTED_IN]->(m:Movie) " +
           "RETURN m ORDER BY m.released")
    List<Movie> findMoviesByActor(@Param("actorName") String actorName);
}
```

`findByTitleAndReleased` illustrates a query derived from the method name. `findMoviesByActor` uses `@Query` to explicitly express the path in the graph. When using custom queries, ensure the `RETURN` clause provides data matching the return type declared by the method; if relationship properties or a different result structure need to be mapped, design the return clause accordingly rather than returning only a single node without enough information.

At the service layer, a transaction should surround a unit of business work requiring consistency. For example, registering a movie along with actor and director links may involve multiple write statements. Placing `@Transactional` on the service method lets the operations participate in the same Spring-managed transaction:

```java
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
    public void registerMovie(/* movie and credit data */) {
        // Validate or save the required nodes.
        // Create or update the related relationships.
        // If an operation fails, the transaction is handled according to rollback rules.
    }
}
```

This is a skeleton illustrating transaction boundaries, not a complete method that compiles as-is because parameters and business body are omitted. For read-only queries, `@Transactional(readOnly = true)` can be considered where appropriate. Check the transaction manager configuration and how Neo4j access operations participate in transactions within the specific application.

When repositories are not flexible enough, Spring Data Neo4j also provides `Neo4jClient` and `Neo4jTemplate` for operations requiring lower-level control. Choose the API based on purpose: repositories for standard domain operations, `@Query` for Cypher queries tied to a repository, and client/template for cases needing greater control over statements or result mapping.

## 7. Optimization and Verification Principles

When data is small, an unoptimized query may still run quickly. As the number of nodes and relationships grows, modeling and querying choices begin to have a noticeable impact. While learning, cultivate these habits:

1. **Create constraints and indexes around actual access patterns.** For instance, look up `Person` by `name` and identify movies by `title` and `released`. Unique constraints both protect integrity and speed up key-based lookups.
2. **Limit traversal scope.** Explicitly specify labels, relationship types, filter conditions, and required depth. Avoid queries traversing all relationship types or unbounded depths when the business flow only needs a few hops.
3. **Return only needed data.** For list screens, projections or compact results are usually better than loading the entire related graph.
4. **Use parameters for input data.** Cypher statements become reusable, easier to read, and safer when user values are not concatenated directly into query strings.
5. **Read execution plans.** Use `EXPLAIN` to inspect the plan Neo4j expects to choose and `PROFILE` to observe actual execution on test data. Check row counts, database hits, and traversal steps before modifying a query.
6. **Test against real Neo4j in integration scope.** Mocking repositories does not prove that Cypher is valid or that relationships are saved correctly. Integration tests confirm mapping and query behavior against the Neo4j version the application runs.

Optimization is not merely about making Cypher shorter. The goal is to read and write accurate business data with reasonable work while keeping the model easy to understand and maintain.

## 8. Guided Practice

Once you understand the diagram and sample data, try completing the following tasks. You can use them as self-check milestones before moving on to deeper lessons:

- Write Cypher to find all movies featuring Keanu Reeves, along with his roles and release years.
- Write Cypher to find all actors in `The Matrix` and inspect the `roles` property on the relationship.
- Map `Person`, `Movie`, and `ACTED_IN` to Java classes; determine which cases require `@RelationshipProperties`.
- Create a repository with a method to find movies by title and release year, then add a `@Query` query to find movies by actor name.
- Propose transaction boundaries for a business operation adding a movie, actors, and related credits.
- Use `EXPLAIN` or `PROFILE` to inspect a query, then explain why constraints, indexes, or result limits help.

If you can explain why `roles` belongs on the relationship, write queries in both business directions, and map the results into a Java model, you have the foundation needed to study Spring Data Neo4j in greater depth. Subsequent lessons can extend this same dataset to focus on each part of the data layer without changing the business context.
