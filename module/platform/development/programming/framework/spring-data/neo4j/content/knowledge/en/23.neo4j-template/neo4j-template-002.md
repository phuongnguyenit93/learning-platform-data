# Performing CRUD Without Declaring a Repository per Type

In Spring Data Neo4j (SDN), repositories are a common way to encapsulate data operations per domain type. However, an application is not required to declare a repository interface for every `@Node` class. `Neo4jTemplate` provides CRUD operations directly on mapped entities; the `Neo4jOperations` interface defines the API that the template implements. As a result, a shared service can save, read, count, and delete multiple entity types by passing the corresponding `Class<T>`.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer using node entities, relationships, repositories, and Cypher. We use `Person`, `Movie`, and the `ACTED_IN` relationship to perform CRUD operations via `Neo4jOperations`, and then decide when to use specialized Cypher queries.

## 1. What is Neo4jTemplate?

`Neo4jTemplate` is the class that provides operations for working with domain objects mapped by SDN. The template implements `Neo4jOperations` and fluent APIs for finding and saving data. SDN's simple repositories also delegate operations to this template.

```mermaid
flowchart TD
    A[Service / Use case] --> B[Neo4jOperations]
    B --> C[Neo4jTemplate]
    C --> D[Mapping metadata and callbacks]
    C --> E[Neo4jClient]
    E --> F[Neo4j database]
    D --> C
```

`Neo4jOperations` is the abstraction and is therefore typically the type to inject into services. The actual bean in the application context is `Neo4jTemplate` or the corresponding implementation provided by SDN configuration. This approach keeps code depending on the operations API instead of instantiating or managing the template directly.

In a Spring Boot application with valid Spring Data Neo4j configuration, inject the Spring-managed bean:

```java
import org.springframework.data.neo4j.core.Neo4jOperations;
import org.springframework.stereotype.Service;

@Service
public class GraphService {

    private final Neo4jOperations neo4jOperations;

    public GraphService(Neo4jOperations neo4jOperations) {
        this.neo4jOperations = neo4jOperations;
    }
}
```

You do not need to call `new Neo4jTemplate(...)` manually in a service. The template requires the Neo4j client, mapping context, entity callbacks, and appropriate transaction configuration; Spring manages those components in the application context.

## 2. No separate repository needed, yet entities still need mapping metadata

Neo4jTemplate works with domain classes already mapped by SDN. Skipping a repository does not mean omitting `@Node`, `@Id`, `@Relationship`, or mapping rules.

Example `Person` node:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Direction;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String personId;
    private String name;
    private Integer born;

    @Relationship(type = "ACTED_IN", direction = Direction.OUTGOING)
    private List<Movie> actedIn = new ArrayList<>();

    // Constructors, getters, and setters omitted.
}
```

`Movie` node:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String movieId;
    private String title;
    private Integer released;

    // No-arg constructor, getters, and setters omitted.
}
```

`Person` and `Movie` remain ordinary SDN entities. The difference is that the service operates directly through `Neo4jOperations` instead of calling `PersonRepository` or `MovieRepository`.

## 3. Saving an entity with save()

`save(T instance)` saves the passed entity and includes related entities according to the object's graph mapping. The return type is the saved entity type itself; use the returned object because persistence may assign IDs, update versions, or apply entity callbacks.

```java
Person person = new Person();
person.setPersonId("P-1042");
person.setName("Keanu Reeves");
person.setBorn(1964);

Person savedPerson = neo4jOperations.save(person);
```

There is no need to declare `PersonRepository` to perform the operation above. `Neo4jOperations` infers the domain type from the passed instance.

When an entity contains relationships, `save()` may persist the entire mapped related graph. Therefore, check the object graph before calling save: relationship collections that are empty, unloaded, or only partially populated can affect the relationship state written to the database. If you only want to update part of the graph, specify which properties are saved and consider `saveAs` or specialized Cypher.

## 4. Saving multiple entities with saveAll()

`saveAll(Iterable<T> instances)` saves a collection of entities of the same type and returns a list of saved entities:

```java
import java.util.List;

Movie matrix = new Movie();
matrix.setMovieId("MOV-001");
matrix.setTitle("The Matrix");
matrix.setReleased(1999);

Movie johnWick = new Movie();
johnWick.setMovieId("MOV-002");
johnWick.setTitle("John Wick");
johnWick.setReleased(2014);

List<Movie> movies = List.of(
    matrix,
    johnWick
);

List<Movie> savedMovies = neo4jOperations.saveAll(movies);
```

Each call to `saveAll` only needs the entity collection; no `MovieRepository` is needed. The method uses generic type `T`, so one call processes instances of the same type. If you need to save different node types, you can call `saveAll` separately per type or wrap multiple operations in a transaction.

`saveAll` also saves related entities according to the mapping. Do not treat it as a command that only writes scalar properties of the root node. For large datasets, split into reasonably sized batches rather than loading a huge collection into memory.

## 5. Reading an entity by ID with findById()

`findById(Object id, Class<T> domainType)` returns `Optional<T>`. The `domainType` parameter tells SDN which entity type to map the result to:

```java
Optional<Person> person = neo4jOperations.findById(42L, Person.class);

person.ifPresent(value ->
    System.out.println(value.getName())
);
```

`Person.class` is required so the mapping context can determine labels, ID property, and relationship structure. The passed ID type must be compatible with the entity's `@Id` property.

You can use the same API to read another entity type:

```java
Optional<Movie> movie = neo4jOperations.findById(7L, Movie.class);
```

Simply change the `id` and `Class<T>`; there is no need to create another repository interface.

## 6. Reading multiple entities by ID or domain type

`findAllById(ids, domainType)` reads entities whose IDs are in the provided list:

```java
import java.util.List;

List<Person> people = neo4jOperations.findAllById(
    List.of(10L, 11L, 12L),
    Person.class
);
```

`findAll(domainType)` reads all entities of the specified type:

```java
List<Movie> movies = neo4jOperations.findAll(Movie.class);
```

Both methods return `List<T>`. `findAll(Movie.class)` can load a large amount of data if the label has many nodes. Do not use it for large list endpoints without limits; use the fluent find API or Cypher with appropriate `SKIP`/`LIMIT`.

## 7. Checking existence and counting entities

The template provides `existsById(id, domainType)` and `count(domainType)`:

```java
boolean exists = neo4jOperations.existsById(42L, Person.class);

long personCount = neo4jOperations.count(Person.class);
long movieCount = neo4jOperations.count(Movie.class);
```

`existsById` checks for an entity by ID within the scope of the domain type. `count(Class<?>)` counts entities belonging to that type. If you need to count under complex graph conditions, use `count(cypherQuery, parameters)` with Cypher returning a count value.

## 8. Deleting entities by ID and domain type

`Neo4jOperations` provides deletion operations by ID and by entity type:

```java
import java.util.List;

neo4jOperations.deleteById(42L, Person.class);

neo4jOperations.deleteAllById(
    List.of(10L, 11L),
    Movie.class
);
```

`deleteById` and `deleteAllById` are documented in the API as deleting the entity along with related entities. Therefore, carefully inspect graph mappings and shared nodes before calling them. A `Movie` node may be referenced by multiple `Person` nodes; do not assume entity deletion will always delete only one root node and one edge.

`deleteAll(domainType)` deletes all entities of the passed domain type:

```java
neo4jOperations.deleteAll(Movie.class);
```

This is a broad-scope operation and must be guarded by business authorization and data checks. Do not confuse it with wiping the entire database or deleting every node type in the graph.

If the requirement is only to delete a specific relationship while keeping the two endpoint nodes, use explicit Cypher via `Neo4jClient` or a dedicated query. The entity-based CRUD API does not replace every graph-level operation.

## 9. A shared CRUD class for multiple entities

Because `Neo4jOperations` methods accept the entity type via generics or `Class<T>`, you can write a shared utility class:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jOperations;
import org.springframework.stereotype.Component;

@Component
public class GraphCrudOperations {

    private final Neo4jOperations neo4j;

    public GraphCrudOperations(Neo4jOperations neo4j) {
        this.neo4j = neo4j;
    }

    public <T> T save(T entity) {
        return neo4j.save(entity);
    }

    public <T> List<T> saveAll(Iterable<T> entities) {
        return neo4j.saveAll(entities);
    }

    public <T> Optional<T> findById(Object id, Class<T> domainType) {
        return neo4j.findById(id, domainType);
    }

    public <T> List<T> findAll(Class<T> domainType) {
        return neo4j.findAll(domainType);
    }

    public <T> List<T> findAllById(
            Iterable<?> ids, Class<T> domainType) {
        return neo4j.findAllById(ids, domainType);
    }

    public <T> boolean existsById(Object id, Class<T> domainType) {
        return neo4j.existsById(id, domainType);
    }

    public long count(Class<?> domainType) {
        return neo4j.count(domainType);
    }

    public <T> void deleteById(Object id, Class<T> domainType) {
        neo4j.deleteById(id, domainType);
    }

    public void deleteAll(Class<?> domainType) {
        neo4j.deleteAll(domainType);
    }
}
```

A service can use the same bean for multiple entity types:

```java
Person savedPerson = graphCrudOperations.save(person);
Optional<Movie> movie = graphCrudOperations.findById(7L, Movie.class);
long totalMovies = graphCrudOperations.count(Movie.class);
```

`Class<T>` lets read methods know the exact entity type to return. This is an important point when using a general API: Java cannot infer the domain type solely from the ID because generic types are erased at runtime.

This utility class should only contain truly shared CRUD operations. Business rules such as registering a person, checking permission to delete a movie, or updating credits should still live in use-case-specific services.

## 10. Using custom Cypher while still mapping to entities

When CRUD by ID is not enough, `Neo4jOperations` has methods accepting Cypher and parameters. `findAll(cypherQuery, parameters, domainType)` executes the query and maps the results back to the specified domain type.

Example of finding people who acted in a movie:

```java
import java.util.Map;

String cypher = """
    MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
    WHERE m.title = $title
    RETURN DISTINCT p
    ORDER BY p.name
    """;

List<Person> actors = neo4jOperations.findAll(
    cypher,
    Map.of("title", "The Matrix"),
    Person.class
);
```

`Person.class` tells SDN to map the returned node to `Person`. Therefore, the query must return an appropriate node, such as `RETURN p`; if it only returns `p.name`, the result is a scalar rather than a `Person` entity.

If the entity has relationships that need to be used, do not assume `RETURN p` will hydrate all related nodes and relationships at every depth. Custom queries must return a graph structure matching the mapping required by the entity; test the relationship results, or use standard read operations when you need the graph according to the default mapping.

Reading a single result with `findOne`:

```java
Optional<Person> actor = neo4jOperations.findOne(
    """
    MATCH (p:Person {personId: $personId})
    RETURN p
    """,
    Map.of("personId", "P-1042"),
    Person.class
);
```

Counting results by condition:

```java
long actorCount = neo4jOperations.count(
    """
    MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
    WHERE m.title = $title
    RETURN count(DISTINCT p)
    """,
    Map.of("title", "The Matrix")
);
```

Always use Cypher parameters instead of directly concatenating input data into the query string. `DISTINCT` is useful when a `Person` node has multiple matching relationships and should not appear repeatedly in the result.

## 11. Transactions when a use case has multiple operations

If a business operation requires multiple reads/writes, place the transaction boundary on the service using `@Transactional`:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.Map;

@Service
public class PersonRegistrationService {

    private final Neo4jOperations neo4j;

    public PersonRegistrationService(Neo4jOperations neo4j) {
        this.neo4j = neo4j;
    }

    @Transactional
    public Person register(Person person) {
        if (person.getPersonId() == null || person.getPersonId().isBlank()) {
            throw new IllegalArgumentException("personId is required");
        }

        boolean alreadyRegistered = neo4j.count(
            "MATCH (p:Person {personId: $personId}) RETURN count(p)",
            Map.of("personId", person.getPersonId())
        ) > 0;

        if (alreadyRegistered) {
            throw new IllegalStateException("Person already exists");
        }

        return neo4j.save(person);
    }
}
```

This example illustrates transaction boundaries and business validation; the ID type must match the entity's actual mapping. If the system receives concurrent requests registering the same code, a check-then-`save` flow does not replace a uniqueness constraint in Neo4j. Create a constraint on the business ID and handle write conflicts.

When a service method is annotated with `@Transactional`, Neo4j operations participating in the corresponding transaction manager can commit or roll back together. Do not open multiple independent transactions if the steps require atomicity.

## 12. Limiting data and operating on part of the graph

`findAll(Class<T>)` loads all entities of a type into a `List`; this is fine for small datasets or bounded admin tasks, but unsuitable for returning large datasets over an API. You can use `findAll` with Cypher containing `ORDER BY`, `SKIP`, and `LIMIT`:

```java
import java.util.List;
import java.util.Map;

List<Movie> movies = neo4jOperations.findAll(
    """
    MATCH (m:Movie)
    WHERE m.released >= $fromYear
    RETURN m
    ORDER BY m.released DESC, m.title ASC
    SKIP $skip
    LIMIT $limit
    """,
    Map.of(
        "fromYear", 2000,
        "skip", 0,
        "limit", 20
    ),
    Movie.class
);
```

If you need to control which properties are saved, the `saveAs` API allows restricting the graph using a predicate or projection type. However, when you want to update an association's properties, the predicate must include that association. The returned object may not be fully hydrated; do not use it as input for a subsequent save without clearly understanding which part of the graph was selected.

If a use case needs to delete a single relationship, update a property on an edge, or perform a graph operation that does not correspond to the full entity mapping, use Cypher via `Neo4jClient`. Choose the API according to the unit of data that actually needs to change.

## 13. Neo4jOperations, Neo4jTemplate, and repositories

| Access approach | Suitable when | Characteristics |
|---|---|---|
| `Neo4jRepository<T, ID>` | A domain type has its own set of queries and CRUD | Clear aggregate-oriented interface; supports derived queries and custom queries |
| `Neo4jOperations` | Multiple entity types share CRUD or a service wants the direct mapping API | General API; pass `Class<T>` when reading, counting, or deleting |
| `Neo4jTemplate` | You need fluent find/save operations implemented by the template | Implementation class combining operations and fluent API |
| `Neo4jClient` | You need fine-grained control over Cypher, results, and mapping | Works closer to queries and driver results |

You do not need to eliminate repositories from every application. Repositories remain useful when each aggregate has its own business queries, method names clearly express use cases, or custom repositories are needed. Neo4jTemplate is a suitable choice when general CRUD is sufficient and you do not want to create many interfaces just to call basic operations.

## 14. Common pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Thinking `@Node` or `@Id` is not needed with template | SDN lacks required mapping metadata | Keep entity mapping just like when using repositories |
| Passing wrong `Class<T>` to `findById` | Incorrect domain-type mapping | Use the class matching the node and ID |
| Passing wrong ID type | Entity not found or query mismatch | Verify `@Id` type and input ID type |
| Calling `findAll()` on a large dataset | Loads too much data into memory | Use bounded Cypher or appropriate fluent find |
| Assuming `save()` only writes the root node | Relationships and related entities may also be saved | Inspect the entire object graph before saving |
| Calling `deleteById()` without considering shared nodes | May affect related entities per the API contract | Check mapping, shared nodes, and test on a representative graph |
| Using `deleteAll(Class)` in regular business flows | Deletes all entities of the domain type | Use only in clearly scoped and guarded tasks |
| Concatenating user input strings into Cypher | Injection risk and syntax errors | Use named parameters in queries |
| Using `existsById` as a duplicate-prevention guarantee | Two concurrent requests can still both pass the check | Create a uniqueness constraint in Neo4j |
| Manually instantiating `Neo4jTemplate` in a service | Bypasses Spring configuration and bean lifecycle | Inject Spring-managed `Neo4jOperations` or template |

## 15. Neo4jTemplate usage checklist

- Entities still have `@Node`, `@Id`, and appropriate relationship mappings.
- Inject `Neo4jOperations` or `Neo4jTemplate` from the Spring context.
- Use `save`/`saveAll` and check relationships present in the object graph.
- Pass the right ID and `Class<T>` to `findById`, `findAllById`, `existsById`.
- Call `findAll(Class)` only when the result count fits comfortably in memory.
- Use `count(Class)` for total entity count by domain type.
- Verify scope before calling `deleteById`, `deleteAllById`, or `deleteAll`.
- Use `@Transactional` when a business flow includes multiple operations that must commit/roll back together.
- Use parameterized Cypher when filtering by relationships or performing specialized graph operations.
- Create uniqueness constraints for business IDs rather than relying solely on `existsById`.
- Test with nodes referenced by multiple other entities before using delete operations.

## 16. Practice exercises

1. Create `Person` and `Movie` entities with `@Node`, `@Id`, `@Relationship`; do not declare repositories for these two types.
2. Inject `Neo4jOperations` into a service and save a `Person` using `save()`.
3. Save a list of `Movie` entities using `saveAll()` and read them back with `findAllById()`.
4. Use `findById`, `existsById`, and `count` for both `Person` and `Movie` by passing `Class<T>`.
5. Write a generic `GraphCrudOperations` class shared across multiple domain types.
6. Use `findAll(cypher, params, Person.class)` to find people who acted in a movie and use `count(cypher, params)` to count distinct people.
7. Write a service with `@Transactional` including an ID check step and saving an entity; add a uniqueness constraint to handle write contention.
8. Inspect the impact of `deleteById` on a graph with shared related nodes; compare with a Cypher query that only deletes one relationship.
9. Replace `findAll(Movie.class)` with a query having `ORDER BY`, `SKIP`, `LIMIT` and compare the number of loaded results.

Once completed, you should be able to use `Neo4jOperations` as a general CRUD API, pass `Class<T>` to select the domain type, and leverage SDN mapping without declaring a separate repository per type. You should also know when template operations suffice and when Cypher is needed to precisely control relationships or data scope.

## References

- [Spring Data Neo4j — FAQ: Do I have to create repositories for each domain class?](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — Neo4jTemplate API 8.1.x](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
- [Spring Data Neo4j — Neo4jOperations API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jOperations.html)
