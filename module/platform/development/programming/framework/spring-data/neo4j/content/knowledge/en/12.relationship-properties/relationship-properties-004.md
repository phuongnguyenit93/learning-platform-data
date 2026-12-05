# Mapping Roles, Ratings, or Link Creation Timestamps

In Neo4j, a relationship not only connects two nodes, it can also carry properties that describe the link itself. For example, a person acting in a movie may take on one or more roles, receive a rating for that appearance, and have a timestamp recording when the credit was created. This information belongs to the `ACTED_IN` relationship, because it depends on both the person and the movie.

Spring Data Neo4j (SDN) maps this kind of data using a class annotated with `@RelationshipProperties`. That class contains the relationship's properties and a `@TargetNode` field pointing to the node at the other end. This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer through node entities, relationships, repositories, and Cypher; the running example uses `Person`, `Movie`, and the `ACTED_IN` relationship.

## 1. When Are Relationship Properties Needed?

Consider the graph:

```mermaid
flowchart LR
    P[Person: Keanu Reeves] -->|ACTED_IN\nroles: Neo\nrating: 9.5\ncreatedAt: 2024-04-20| M[Movie: The Matrix]
```

`Person` describes a person, and `Movie` describes a movie. `roles`, `rating`, and `createdAt` describe that person's participation in that specific movie:

- `roles`: the roles played by that person in the movie.
- `rating`: the rating for this appearance or credit.
- `createdAt`: the timestamp when the credit was recorded in the system.

If `roles` were placed on the `Person` node, we could not distinguish which roles the person played in each movie. If `rating` were placed on the `Movie` node, we would not know which actor the rating belonged to. The relationship is the right place because these values vary for each `Person`–`Movie` pair.

| Data | Where to Store | Reason |
|---|---|---|
| Person's name, birth year | `Person` node | Describes the person independently of a specific movie |
| Title, release year | `Movie` node | Describes the movie |
| Roles in the movie | `ACTED_IN` relationship | Depends on both the person and the movie |
| Credit rating | `ACTED_IN` relationship | Rating applies to the specific appearance |
| Credit creation timestamp | `ACTED_IN` relationship | Records when the link was created |

If the information has its own lifecycle, identity, and multiple independent attributes like a separate entity, consider modeling it as a node instead of continuing to expand relationship properties. Relationship properties fit data that describes the link between two nodes.

## 2. Java Model with @RelationshipProperties

In SDN, a relationship properties class is annotated with `@RelationshipProperties`. This class typically has:

- A `@RelationshipId` field for SDN to identify the mapped relationship.
- Java fields corresponding to the relationship's properties.
- A `@TargetNode` field pointing to the node at the other end of the relationship.

Example `ActingCredit` class:

```java
import java.time.ZonedDateTime;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Property;
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    private List<String> roles;

    private Double rating;

    @Property("created_at")
    private ZonedDateTime createdAt;

    @TargetNode
    private Movie movie;

    // Constructors, getters, and setters are omitted to focus on mapping.
}
```

`@RelationshipProperties` and the schema annotations in the example belong to the `org.springframework.data.neo4j.core.schema` package. `@RelationshipId` is metadata for SDN to track the relationship during reads/writes; it is not a business-issued credit code. Do not assign a value to this field manually and do not expose it as a business ID.

`@TargetNode` identifies the `Movie` node at the other end of the relationship. The remaining fields such as `roles`, `rating`, and `createdAt` are properties on the edge. `@Property("created_at")` maps the Java field name `createdAt` to the Neo4j property `created_at`; if using the default name, this annotation can be omitted.

### 2.1. Declaring the Relationship on the Source Node

The `Person` class contains the collection of credits:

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

    @Relationship(type = "ACTED_IN", direction = Direction.OUTGOING)
    private List<ActingCredit> actingCredits = new ArrayList<>();
}
```

`@Relationship` remains the place where the `ACTED_IN` relationship type and the direction from `Person` to `Movie` are declared. The field type is `List<ActingCredit>` instead of `List<Movie>` because the application needs to access both the edge properties and the target node.

The target node `Movie` can be declared as follows:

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
}
```

The auto-generated IDs here only illustrate node mapping. In a real application, choose IDs that match the domain's identification rules.

## 3. Choosing Java Types for Each Relationship Property

The Java type needs to be compatible with property types supported by Neo4j and how the application uses the data.

| Meaning | Illustrative Java Type | Example Value |
|---|---|---|
| List of roles | `List<String>` | `List.of("Neo", "Mr. Anderson")` |
| Rating score | `Double` | `9.5` |
| Creation timestamp with timezone | `ZonedDateTime` | `2024-04-20T09:30:00Z` |
| Recorded date, no time needed | `LocalDate` | `2024-04-20` |
| Status flag | `Boolean` | `true` |

Neo4j supports simple property types such as strings, numbers, booleans, homogeneous arrays of values, and supported temporal types. For the `roles` list, elements must have the same data type and must not contain `null`. Do not use an arbitrary Java collection as a nested object structure for a relationship property; if elements have multiple fields and their own lifecycle, model them more explicitly.

### 3.1. Roles with List<String>

An actor can take on multiple roles in the same movie, so `List<String>` is a suitable choice:

```java
credit.setRoles(List.of("Neo", "Thomas Anderson"));
```

Neo4j stores this list as a string array property. If the business allows only a single role, you can use `String role`; there is no need to create a collection when the domain does not require multiple values.

### 3.2. Rating with Double

`Double` is suitable when the score has a fractional part:

```java
credit.setRating(9.5);
```

`Double` can accept `null`, which is useful if the credit has not been rated yet. Validate the value range at the business layer, such as scores from `0.0` to `10.0`. If financial calculations or exact decimal precision are required, consider an appropriate storage and numeric conversion strategy rather than defaulting to floating-point numbers.

### 3.3. Timestamp with ZonedDateTime

If you need to record a point in time with a time zone, `ZonedDateTime` matches Neo4j's `datetime` property:

```java
ZonedDateTime createdAt = ZonedDateTime.now(ZoneOffset.UTC);
credit.setCreatedAt(createdAt);
```

To store timestamps consistently in UTC, the application can normalize them before writing. If only a calendar date such as a contract signing date is needed, use `LocalDate`; if date and time are needed without storing time zone information, use `LocalDateTime` after agreeing on an interpretation convention. Choose temporal types based on business semantics, not solely on display formatting.

## 4. Creating Relationships and Properties with Cypher

The following example creates or finds `Person` and `Movie` nodes, then creates the `ACTED_IN` relationship and assigns properties to the edge:

```cypher
MERGE (p:Person {personId: 'P-1042'})
SET p.name = 'Keanu Reeves'

MERGE (m:Movie {movieId: 'MOV-001'})
SET m.title = 'The Matrix',
    m.released = 1999

MERGE (p)-[credit:ACTED_IN]->(m)
ON CREATE SET
    credit.roles = ['Neo'],
    credit.rating = 9.5,
    credit.created_at = datetime('2024-04-20T09:30:00Z');
```

`roles`, `rating`, and `created_at` reside on the relationship variable `credit`, not on `p` or `m`. `ON CREATE SET` assigns the creation timestamp only when the relationship is newly created; if the query is run again, the original timestamp is not altered.

If you want to update the rating later, you can update that property individually:

```cypher
MATCH (p:Person {personId: $personId})
      -[credit:ACTED_IN]->
      (m:Movie {movieId: $movieId})
SET credit.rating = $rating
RETURN credit.rating AS rating;
```

Parameters help reuse query plans and avoid concatenating input data directly into Cypher strings. Validate `$rating` at the service layer before executing.

## 5. Reading Relationship Properties Through Entities

When SDN reads a `Person` along with the `ACTED_IN` relationship, each `ActingCredit` element can provide both the edge's properties and the target node:

```java
Person person = personRepository.findById(personId)
    .orElseThrow();

for (ActingCredit credit : person.getActingCredits()) {
    Movie movie = credit.getMovie();

    System.out.println("Movie: " + movie.getTitle());
    System.out.println("Roles: " + credit.getRoles());
    System.out.println("Rating: " + credit.getRating());
    System.out.println("Created: " + credit.getCreatedAt());
}
```

The snippet assumes getters and the repository have been declared. Relationships are mapped according to the query scope and SDN's relationship loading configuration. Do not assume all relationships at every depth are automatically loaded when reading a node; check the query, mapping, and fetch depth the application uses.

If you need to display a screen with only the movie title, roles, and rating, you can create an appropriate DTO/projection to fetch only the required data. It is unnecessary to load a large graph just to read a few relationship properties.

## 6. Updating Relationship Properties

After reading the entity, the application can modify the relationship's properties and save the graph back according to SDN's mapping rules:

```java
Person person = personRepository.findById(personId)
    .orElseThrow();

ActingCredit credit = person.getActingCredits().stream()
    .filter(item -> item.getMovie().getMovieId().equals(movieId))
    .findFirst()
    .orElseThrow();

credit.setRoles(List.of("Neo"));
credit.setRating(9.8);

personRepository.save(person);
```

This is a condensed example, assuming `Movie` has a `getMovieId()` getter and `ActingCredit` has corresponding getters/setters. Before saving, verify that the entity and related relationships have been loaded sufficiently to represent the state you intend to write. When only part of the graph is in memory, do not assume a missing relationship always means deletion from the database; choose a dedicated update query or load the appropriate aggregate.

If updating via Cypher directly through `@Query` or `Neo4jClient`, entity data currently in memory may not reflect the new changes. Reload it when you need to use the updated state.

### 6.1. createdAt and updatedAt

These two timestamps have different meanings:

- `createdAt`: the timestamp when the relationship was first created; typically set only in `ON CREATE SET`.
- `updatedAt`: the timestamp when relationship properties or information were most recently updated; can be set on each update.

Example:

```cypher
MATCH (p:Person {personId: $personId})
      -[credit:ACTED_IN]->
      (m:Movie {movieId: $movieId})
SET credit.rating = $rating,
    credit.updated_at = datetime()
RETURN credit;
```

In the Java entity, you can additionally map `updatedAt` with `ZonedDateTime` and `@Property("updated_at")`. If multiple services write data, clearly specify which service is responsible for updating timestamps so the values remain consistent and meaningful.

## 7. Multiple Relationships of the Same Type Between a Pair of Nodes

Neo4j can store multiple relationships of the same type between the same two nodes. For example, a person may have multiple credits or multiple separately recorded appearances for the same movie. Each relationship has its own properties and is identified separately in the database.

When the domain allows multiple such relationships, the `List<ActingCredit>` collection can hold multiple elements pointing to the same `Movie`. `@RelationshipId` helps SDN distinguish mapped relationships. Do not use the `Person`–`Movie` pair as a unique key if the business truly allows multiple credits between the same pair of nodes.

If the business allows only one `ACTED_IN` between a person and a movie, enforce this rule when writing data. Do not assume `Set<ActingCredit>` or a Java collection type automatically creates a uniqueness constraint in Neo4j. Support for relationship constraints and their conditions depends on the Neo4j version/edition; if the rules are complex, consider modeling a credit as a separate node.

## 8. When Should a Relationship Become a Node?

Relationship properties are well suited when data only describes the link. However, an `ActingCredit` may become a separate entity if it needs:

- An independent business ID referenced from multiple places.
- Multiple other relationships connecting directly to the credit itself.
- Its own lifecycle such as approval, cancellation, editing statuses, and change history.
- Multiple groups of attributes or separate security rules.

In that case, `ActingCredit` can be modeled as a node:

```mermaid
flowchart LR
    P[Person] -->|HAS_CREDIT| C[ActingCredit node]
    C -->|FOR_MOVIE| M[Movie]
```

When only roles, ratings, and timestamps tied to a person–movie pair are needed, a `@RelationshipProperties` class is usually simpler and closer to the graph model.

## 9. Common Pitfalls and How to Fix Them

| Mistake | Consequence | How to Handle |
|---|---|---|
| Putting `roles` on `Person` | Cannot determine which movie a role belongs to | Move the property to a `@RelationshipProperties` class |
| Forgetting `@TargetNode` | SDN has no explicit field for the node at the other end | Declare the target field with `@TargetNode` |
| Using `List<Movie>` when edge properties need to be read | Nowhere to map `rating`, `roles`, `createdAt` | Use `List<ActingCredit>` |
| Assigning `@RelationshipId` manually | Confuses internal metadata with a business ID | Let SDN manage the relationship ID field |
| Using an unsuitable temporal type | Loses or misinterprets timezone information | Choose `ZonedDateTime`, `LocalDate`, or another type based on semantics |
| Overwriting `createdAt` on every update | Loses the original creation timestamp | Set `createdAt` only when creating the relationship; use a separate `updatedAt` |
| Saving an entity with only part of the graph loaded | May leave relationship state in an unintended state | Load the proper aggregate or update the edge with a dedicated query |
| Not validating rating or roles | Data fails to meet business rules | Validate value ranges and input lists in the service |

## 10. Relationship Properties Design Checklist

- Identify properties that truly describe the link between two nodes.
- Declare a `@RelationshipProperties` class for those properties.
- Include a `@TargetNode` field pointing to the right node at the other end.
- Use `@RelationshipId` as persistence metadata, not as a business ID.
- Declare `@Relationship(type = ..., direction = ...)` on the source node's field.
- Choose Java types compatible with Neo4j properties: `List<String>`, `Double`, `ZonedDateTime`, `LocalDate`, etc.
- Use `@Property` if the property name in Neo4j differs from the Java field name.
- Clearly distinguish creation and update timestamps; do not overwrite `createdAt` when modifying data.
- Verify loaded data before saving the graph back.
- Consider turning a relationship into a node if it has its own identity or lifecycle.

## 11. Practice Exercises

1. Create an `ActingCredit` class with `roles`, `rating`, `createdAt`, and `@TargetNode Movie`.
2. Map `Person.actingCredits` with `@Relationship(type = "ACTED_IN", direction = Direction.OUTGOING)`.
3. Write Cypher to create a relationship with `roles = ['Neo']`, `rating = 9.5`, and `created_at = datetime(...)`.
4. Read a person's list of credits and print the movie title along with the roles, rating, and creation timestamp.
5. Write a query to update `rating` and `updated_at` while keeping `created_at` unchanged.
6. Design a scenario where one person has two distinct credits with the same movie; explain how `@RelationshipId` distinguishes the relationships.
7. Propose when `ActingCredit` should become a separate node and redraw the corresponding graph.

Upon completion, you should know whether to place data on a node or a relationship, map edge properties into Java, and read/write them via SDN or Cypher. This skill helps keep the movie–actor model semantically accurate: roles, ratings, and creation timestamps belong to an appearance in a specific movie, rather than being mistakenly attached to the person or movie in general.
