# How Does a Neo4j Record Differ from a Domain Model Entity?

When running Cypher with the Neo4j Java Driver, results are returned as `Record` objects. A `Record` represents a result row with named fields and their corresponding values. In Spring Data Neo4j (SDN), an entity such as `Person` or `Movie` represents an object in the application model, mapped from graph nodes and relationships. Both concepts may hold data related to the same person or movie, but they have different roles and structures.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer through node entities, relationships, repositories, and Cypher queries. The examples use `Person`, `Movie`, and `ACTED_IN` to distinguish driver row results from domain entities, as well as to choose the appropriate mapping approach when using repositories, `@Query`, or `Neo4jClient`.

## 1. A Record Is a Query Result Row

Neo4j stores data as a graph consisting of nodes, relationships, and properties. When running a query, Cypher produces a result stream made up of rows. Each row is a `Record`; each column is identified by its name or alias in the `RETURN` clause.

Example:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p.name AS actorName,
       m.title AS movieTitle;
```

If an actor appears in three movies, the query may return three rows:

| actorName | movieTitle |
|---|---|
| Keanu Reeves | The Matrix |
| Keanu Reeves | John Wick |
| Keanu Reeves | Speed |

Each row is a `Record` with two fields: `actorName` and `movieTitle`. A `Record` is neither a `Person` node nor a `Person` entity managed by SDN. It only describes the data of a single row in that query result.

In the Java Driver, the `org.neo4j.driver.Record` type provides access to the row's fields. Calling `record.get("actorName")` returns a `Value`; from `Value`, the application converts it to the appropriate Java type such as a string, number, boolean, node, or relationship.

## 2. An Entity Is an Object in the Application Model

An SDN entity is a Java class mapped to a node in Neo4j using the `@Node` annotation. The fields of the class represent node properties; fields annotated with `@Relationship` describe links to other nodes.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
    private Integer born;

    // Constructor, getter, and setter omitted.
}
```

When a repository reads an entity:

```java
Optional<Person> person = personRepository.findById(id);
```

SDN uses mapping metadata to convert Neo4j data into a `Person` instance. This instance fits the data types and behavior used by the service/domain layer. An entity can contain an ID, version, relationship properties, business methods, and invariants that a raw result row does not have.

In many applications, the `@Node` class serves as both the persistence entity and part of the domain model. In applications with a complex domain model, you can separate the persistence entity from the domain object and convert between the two types. Regardless of the choice, you must distinguish the role of an entity from a result row returned by the driver.

## 3. Record, Value, Node, and Entity Are Not the Same Type

The following types appear at different layers:

| Type | Typical Package | Meaning |
|---|---|---|
| `Record` | `org.neo4j.driver.Record` | A query result row containing named fields |
| `Value` | `org.neo4j.driver.Value` | The value of a field in a `Record`; can be a scalar or a graph value |
| `Node` | `org.neo4j.driver.types.Node` | A node at the Neo4j Java Driver API level |
| `Relationship` | `org.neo4j.driver.types.Relationship` | A relationship at the driver API level |
| `Person` | Application class with `@Node("Person")` | Java entity mapped by SDN |

If Cypher returns:

```cypher
MATCH (p:Person {name: $name})
RETURN p AS person;
```

the result is still a `Record` with a `person` field. That field's value is a `Value` that can represent a node. Using `RETURN p` does not automatically turn the result row into a `Person` entity; the SDN layer must perform mapping if the application wants to receive an entity.

Similarly, `RETURN p.name AS name` returns a scalar field, not a node. `RETURN p, m` returns two graph values in the same row; `RETURN p, m.title AS title` mixes a node value and a scalar. The shape of the result depends entirely on the expressions returned.

## 4. A Record Is Row-Based Data; an Entity Can Represent Part of a Graph

A result row typically describes a combination of values. An entity, on the other hand, is designed around a domain object in the application model and can contain relationships to other entities.

Query example:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p AS person, m AS movie;
```

If a person acts in multiple movies, that person appears in multiple `Record` rows, each containing the same `person` node but a different `movie` node. You cannot conclude that each row represents a separate `Person`.

If the goal is a summary object per person, you can aggregate the results:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p.personId AS personId,
       p.name AS name,
       collect(m.title) AS movieTitles,
       count(DISTINCT m) AS movieCount;
```

In this case, each row can describe a `PersonSummary` with a list of movies and a movie count. `PersonSummary` is a DTO/projection serving a use case; it is not necessarily a `Person` entity that can be saved back via a repository.

## 5. Reading Records Directly from the Neo4j Java Driver

When working directly with the driver, each `Record` provides the fields returned by the query. Illustrative example:

```java
try (var session = driver.session()) {
    var result = session.run("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        WHERE p.name = $name
        RETURN p.name AS actorName,
               m.title AS movieTitle
        ORDER BY movieTitle
        """, Map.of("name", "Keanu Reeves"));

    while (result.hasNext()) {
        org.neo4j.driver.Record record = result.next();

        String actorName = record.get("actorName").asString();
        String movieTitle = record.get("movieTitle").asString();

        System.out.println(actorName + " - " + movieTitle);
    }
}
```

This snippet uses the Java Driver directly. `record.get(...)` returns a `Value`; `asString()` converts the value to a `String`. The names `actorName` and `movieTitle` must match the aliases in `RETURN`. If you rename an alias without updating the record-reading code, the application may throw an error because the corresponding field cannot be found.

When checking optional data, do not immediately call `asString()` or `asLong()` on a value that could be `null`. Check `Value.isNull()` first or use a conversion method with an appropriate default value. Choose the conversion method for the right type: `asLong()` for long integers, `asDouble()` for floating-point numbers, and `asBoolean()` for booleans.

## 6. Mapping Results to Entities via a Repository

If the goal is to work with entities in the SDN model, prefer using a repository. Example:

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {

    Optional<Person> findByName(String name);
}
```

Spring Data parses the method name, executes the appropriate query, and maps the result to `Person`. The service does not need to manually read `Record` objects or convert individual properties.

For custom Cypher queries, a repository can use `@Query`:

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {

    @Query("""
        MATCH (p:Person {personId: $personId})
        RETURN p
        """)
    Optional<Person> findGraphPerson(String personId);
}
```

In this case, `RETURN p` provides the node for SDN to map into the `Person` type. If the entity needs relationships or additional data, the query must return enough structure to satisfy what the entity's mapping requires. You should not assume that returning only the root node is enough to materialize every relationship at every depth.

## 7. When the Result Is a DTO or Projection

Many queries are not meant to load a full entity. For example, a statistics screen needs a person's ID, name, and movie count. You can declare a projection:

```java
public interface PersonMovieStats {
    String getPersonId();
    String getName();
    Long getMovieCount();
}
```

The repository returns the projection using matching aliases:

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {

    @Query("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        RETURN p.personId AS personId,
               p.name AS name,
               count(DISTINCT m) AS movieCount
        ORDER BY name
        """)
    List<PersonMovieStats> findMovieStats();
}
```

The alias names in `RETURN` need to match the properties expected by the projection. A projection is a result shape tailored to a use case; it does not automatically become an entity on which you can call `save()`.

When using a DTO class or Java record instead of an interface projection, check the constructor mapping rules and supported data types for the SDN version you are using. For complex results, you can explicitly map them using `Neo4jClient`.

## 8. Using Neo4jClient to Map a Record to a DTO

`Neo4jClient` lets the application control both the Cypher query and how each result row is converted to a Java type. This provides a clear boundary between the driver API and application DTOs.

DTO example:

```java
public record PersonMovieSummary(
        String personId,
        String name,
        long movieCount) {
}
```

Mapping example:

```java
List<PersonMovieSummary> summaries = neo4jClient.query("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        RETURN p.personId AS personId,
               p.name AS name,
               count(DISTINCT m) AS movieCount
        ORDER BY name
        """)
    .fetchAs(PersonMovieSummary.class)
    .mappedBy((typeSystem, record) -> new PersonMovieSummary(
        record.get("personId").asString(),
        record.get("name").asString(),
        record.get("movieCount").asLong()
    ))
    .all();
```

Here `record` is an `org.neo4j.driver.Record` passed to the mapping callback. `mappedBy` converts each result row into a `PersonMovieSummary`; `all()` collects the DTOs into a list. The callback must read the exact aliases and convert to the right types. If a field can be null, you must handle null before calling conversion methods.

There is no need to convert a `Record` into an entity just to display a report. DTOs/projections ensure the result only contains the data needed by the use case and avoid constructing an unnecessarily large object graph.

## 9. Choosing a Mapping Approach by Purpose

| Purpose | Suitable API | Common Result Type |
|---|---|---|
| Read, save, and update an entity | `Neo4jRepository` | `Person`, `Movie`, `Optional<Person>` |
| Run a Cypher query while still wanting SDN entities | Repository with `@Query` | Entity or collection of entities |
| Return a set of fields for a screen/report | Projection or DTO | `PersonMovieStats`, `PersonMovieSummary` |
| Control each field of the driver result | `Neo4jClient` with `fetchAs(...).mappedBy(...)` | DTO or custom Java type |
| Work directly at the driver layer | Neo4j Java Driver | `Record`, `Value`, `Node`, `Relationship`, `Path` |

A useful rule of thumb: if the service needs the behavior and relationships of a domain entity, return an entity; if the service only needs data for a task or screen, return a projection/DTO; if you need fine-grained mapping control at the driver row level, use `Neo4jClient` or the driver directly.

## 10. Common Mistakes When Confusing Record with Entity

| Misconception | Consequence | How to Handle |
|---|---|---|
| Treating a `Record` as a node | Misinterpreting the result row structure | Check the aliases and individual field values |
| Assuming `RETURN p` automatically returns a `Person` | Confusing driver types with SDN types | Use repository mapping or map via `Neo4jClient` |
| Calling `record.get("name").asString()` when a field can be null | Runtime conversion error | Check `Value.isNull()` before converting |
| Renaming a Cypher alias but forgetting to update the callback | Key not found or reading wrong data | Keep aliases synchronized with projection/DTO names |
| Returning multiple rows and treating each row as an aggregate | The same entity appears repeatedly per relationship | Use `collect`, `DISTINCT`, or group results appropriately |
| Using a DTO like an entity to call `save()` | DTO lacks mapping metadata and persistence state | Convert the DTO to an entity or use the appropriate repository |
| Returning an entity for a report that only needs a few scalars | Unnecessary data loading and coupling | Use a projection or DTO |

## 11. Result Mapping Design Checklist

- Read the expressions in `RETURN` and the alias of each field clearly.
- Determine whether the result is a scalar, node, relationship, path, or combination of multiple values.
- Do not confuse `org.neo4j.driver.Record` with a `@Node` entity or a Java `record`.
- If an entity is needed, use repository mapping and return a structure compatible with the entity.
- If a projection is needed, match aliases to getter/property names.
- If using `Neo4jClient`, convert each `Value` to the proper Java type and handle nulls.
- If a query produces multiple rows for the same node, consider `DISTINCT` or aggregation.
- Return only the required fields to avoid over-fetching data.
- Test mapping with data that has missing relationships, null properties, and multiple relationships.

## 12. Practice Exercises

1. Run a Cypher query returning `p.name AS actorName` and `m.title AS movieTitle`; explain why each row is a `Record`.
2. Use the Neo4j Java Driver to read both aliases from a `Record` and convert `Value` to `String`.
3. Write `PersonRepository.findByName` and compare the return type with reading a `Record` directly.
4. Write a `@Query` returning node `p` and map it to `Person`.
5. Write a `PersonMovieStats` projection with `personId`, `name`, and `movieCount`, ensuring the Cypher aliases match.
6. Use `Neo4jClient.fetchAs(...).mappedBy(...)` to convert a `Record` into a `PersonMovieSummary` DTO.
7. Create a query where one person acts in multiple movies; compare the row count before and after using `collect(m.title)`.
8. Test a case where a property can be null and handle `Value` before calling `asString()`.

Once completed, you should be able to explain that a `Record` is a driver result row, a `Value` is the value of a single field, and an entity is an object mapped by SDN into the application model. From there, you can choose a repository, projection, DTO, or `Neo4jClient` according to the data shape and the responsibilities of the layer being implemented.
