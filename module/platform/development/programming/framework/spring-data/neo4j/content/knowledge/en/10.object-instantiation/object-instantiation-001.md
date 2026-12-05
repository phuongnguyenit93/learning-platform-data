# How SDN Instantiates Entities from Records and Populates Properties

When querying Neo4j, the application receives result rows (`Record`) containing values such as nodes, relationships, paths, or scalars. Spring Data Neo4j (SDN) uses entity metadata to convert the appropriate values into Java objects. This process consists of two main steps: **instantiating the object** using a constructor or factory method, and then **populating the remaining properties** from the retrieved data.

Understanding this process helps you choose the right constructor, design immutable entities, handle optional fields, and avoid errors when constructor parameters do not match property names. It is also important to distinguish Neo4j Java Driver's `Record` from Java's `record`: one is a query result row, and the other is a data class type with a canonical constructor.

## 1. From Cypher Results to Java Entities

Neo4j Java Driver returns query results as `Record` instances. Each record has named fields; each field holds a `Value`. A value can represent a node, relationship, path, number, string, boolean, temporal value, or other data structure.

Example query:

```cypher
MATCH (m:Film {movie_id: $movieId})
RETURN m
```

A record has a field `m`, and the value of that field represents the `Film` node. When a repository or SDN's mapping API receives this node, the mapping layer reads its labels and properties, matches them against the metadata of the `@Node` class, converts data types, and builds the entity.

```mermaid
flowchart TD
    A[Cypher query] --> B[Neo4j Driver Record]
    B --> C[Value: Node / Relationship / Path / Scalar]
    C --> D[SDN mapping metadata]
    D --> E[Convert values to Java property types]
    E --> F[Select persistence constructor or factory]
    F --> G[Create entity instance]
    G --> H[Populate remaining properties]
    H --> I[Mapped entity]
```

Mapping metadata is built from annotations such as `@Node`, `@Id`, `@Property`, `@Relationship`, and `@RelationshipProperties`. The metadata tells SDN which label represents the entity, which properties correspond to which Java fields, and which relationships need to be mapped.

Not every `Record` automatically becomes an entity. If a query only returns scalars such as `title`, `count`, or `revenue`, the results are usually better suited for a projection or DTO. To map to an entity, the query must return a node/relationship structure that matches the mapping expected by the SDN API in use.

## 2. How Does SDN Choose a Constructor for Instantiation?

Spring Data uses a constructor or factory method identified as the persistence creator to instantiate an entity. Common rules:

1. If there is a static factory method annotated with `@PersistenceCreator`, Spring Data can use that factory method.
2. If the class has only one constructor, that constructor is used.
3. If there are multiple constructors, the constructor annotated with `@PersistenceCreator` is the explicit choice.
4. For a Java record, the canonical constructor is used to create the instance.
5. If none of the above applies and there is a no-arg constructor, Spring Data can use that constructor and populate properties afterward.

When there are multiple constructors, you should explicitly mark the constructor intended for persistence so it does not break if another constructor is added later. The `@PersistenceCreator` annotation belongs to Spring Data Commons:

```java
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Film")
public class Movie {

    @Id
    @Property("movie_id")
    private final String movieId;

    private final String title;

    @Property("released")
    private final Integer releaseYear;

    @PersistenceCreator
    public Movie(String movieId, String title, Integer releaseYear) {
        this.movieId = movieId;
        this.title = title;
        this.releaseYear = releaseYear;
    }

    public String getMovieId() { return movieId; }
    public String getTitle() { return title; }
    public Integer getReleaseYear() { return releaseYear; }
}
```

In this example, SDN reads the `movie_id`, `title`, and `released` properties, converts their data types, and passes them in order to the constructor. The fields are `final`, so the object is created with its complete state right from the start and requires no setters to mutate them.

If the class only has this constructor, `@PersistenceCreator` may not be strictly required. However, the annotation makes the intent clear, especially when the class gains additional constructors for business logic or other factories.

## 3. Matching Constructor Parameters to Properties

Constructor parameter names must correspond to persistent property names in the Java model. The name stored in Neo4j can differ via `@Property`, but the database alias does not replace the Java property name when matching parameters.

Example:

```java
@Node("Film")
public class Movie {

    @Id
    @Property("movie_id")
    private final String movieId;

    @Property("released")
    private final Integer releaseYear;

    @PersistenceCreator
    public Movie(String movieId, Integer releaseYear) {
        this.movieId = movieId;
        this.releaseYear = releaseYear;
    }
}
```

The correct parameter names are `movieId` and `releaseYear`, not `movie_id` and `released`. SDN uses `@Property` metadata to read the correct property name in Neo4j, then maps the value to the corresponding persistent property in Java.

For Spring Data to read parameter names via reflection, compile Java with the `-parameters` flag or provide equivalent parameter name metadata through your build configuration. If parameter names are not retained and no alternative metadata is available, constructor matching may fail or fail to determine which property to pass.

Constructors should accept the necessary properties and assign them directly to fields. Avoid placing database queries, HTTP calls, or side effects inside constructors; SDN invokes the constructor while mapping data, so constructors with side effects make reading entities unpredictable and hard to test.

## 4. Using `@PersistenceCreator` with Multiple Constructors

An entity may have a full constructor for persistence and convenience constructors for business code. Mark the full constructor with `@PersistenceCreator` so Spring Data does not pick the wrong one:

```java
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private final String personId;

    private final String name;

    private final Integer age;

    @PersistenceCreator
    public Person(String personId, String name, Integer age) {
        this.personId = personId;
        this.name = name;
        this.age = age;
    }

    public Person(String personId, String name) {
        this(personId, name, null);
    }

    public String getPersonId() { return personId; }
    public String getName() { return name; }
    public Integer getAge() { return age; }
}
```

The three-argument constructor is the persistence creator. The two-argument constructor is merely a convenience API for the application. When SDN reads an entity that has all three properties, it still uses the annotated constructor and passes `age` if data is present.

If using a static factory method, you can annotate the factory with `@PersistenceCreator`. The factory must return the entity type and accept parameters corresponding to persistent properties. Choose one clear instantiation mechanism; do not leave multiple constructors or factories looking equally eligible without guidance.

## 5. Using a No-Arg Constructor and Populating Properties Afterward

Mutable entities typically have a no-arg constructor, after which SDN populates uninitialized properties. Assignment can happen via setters or field access depending on how the property is modeled.

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class MutablePerson {

    @Id
    private String personId;

    private String name;

    private Integer age;

    protected MutablePerson() {
        // Constructor for persistence.
    }

    public String getPersonId() { return personId; }
    public void setPersonId(String personId) { this.personId = personId; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public Integer getAge() { return age; }
    public void setAge(Integer age) { this.age = age; }
}
```

Here, SDN creates `MutablePerson` using the no-arg constructor and then populates `personId`, `name`, and `age` from the node. The no-arg constructor can be `protected`; it does not need to be public just to support mapping.

In Spring Data's property population mechanism, the usual order of preference is:

1. If a wither method exists for the property, Spring Data uses the wither to obtain a new instance with the updated value.
2. If a matching setter exists, the setter is called.
3. If neither a matching setter nor a wither exists, Spring Data can set the field directly.

Properties already passed via the persistence constructor do not need to be populated again afterward. This allows immutable entities to be constructed once with their required values, while mutable entities can receive remaining values.

Do not mix `final` fields with the expectation that SDN will update them via setters after instantiation. For immutable fields, pass the values into the persistence constructor or use an appropriate wither design if a property needs to be changed by creating a new instance.

## 6. Immutable Entities, Withers, and Values Generated After Saving

Immutable entities use `final` fields and expose no setters. This design reduces the chance of unintended object mutation, though all values required during mapping must be passed via the constructor or handled by creating a new instance.

A special case is a value generated during the save operation, such as a database-generated ID. If an entity needs to receive the new value after an insert without having a setter, a wither method can return a copy with the generated ID:

```java
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Note")
public class Note {

    @Id
    @GeneratedValue
    private final Long id;

    private final String text;

    @PersistenceCreator
    public Note(Long id, String text) {
        this.id = id;
        this.text = text;
    }

    public Note withId(Long generatedId) {
        return new Note(generatedId, text);
    }

    public Long getId() { return id; }
    public String getText() { return text; }
}
```

`withId` returns a new instance, preserving `text` and replacing the ID. This is the design pattern for immutable entities when mapping needs to update a value after a save operation. Be sure to select the proper `@GeneratedValue` strategy and ID type according to your project's Neo4j/SDN configuration; do not use this example in place of an existing business key in the graph.

If strict immutability is not needed, setters or mutable fields may be simpler. Choose based on domain requirements and state-control needs rather than adding withers solely because the framework supports them.

## 7. Java Records and Canonical Constructors

A Java `record` is an immutable data type whose components are declared directly in its header. The compiler generates a canonical constructor accepting all components in exact order. Spring Data supports using the canonical constructor to instantiate records.

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Film")
public record MovieView(
    @Id @Property("movie_id") String movieId,
    String title,
    @Property("released") Integer releaseYear
) {}
```

The `movieId`, `title`, and `releaseYear` components are passed into the canonical constructor. Annotations map components to the corresponding Neo4j label and properties. Records suit small, immutable entities or clearly structured projections. If you need field-by-field mutable updates, consider a regular class.

Java records and Neo4j Driver's `Record` are two distinct concepts:

| Name | Meaning | Role |
| --- | --- | --- |
| Neo4j Driver `Record` | A row in a Cypher result, consisting of named fields and `Value`s | Data source read by SDN or a mapper |
| Java `record` | A data class type with components and a canonical constructor | Can serve as an entity/DTO type created from data |

## 8. Data Types and Property Conversion

Before invoking a constructor or setting fields, SDN needs to convert values from Neo4j to the corresponding Java types. Basic types and many common data types are supported out of the box, but the Java type and the type stored in Neo4j must be compatible.

Examples:

| Neo4j Value | Common Java Type |
| --- | --- |
| String | `String` |
| Integer | `Integer`, `Long` depending on value range |
| Float | `Double` |
| Boolean | `Boolean` |
| Date | `java.time.LocalDate` |
| LocalDateTime | `java.time.LocalDateTime` |
| DateTime | `java.time.ZonedDateTime` or appropriate temporal type |
| Homogeneous array/list | Corresponding collection or array |

Do not rely on implicit type coercion if data may exceed value ranges or has special temporal rules. For instance, `Integer` is unsuitable for counters that may exceed 32-bit limits; `LocalDateTime` contains no time zone and cannot replace `ZonedDateTime` when business logic requires preserving offset/zone.

For custom domain types, you can register a custom converter using Spring Data Neo4j's conversion mechanism. Converters should clearly describe how to convert between the Java type and Neo4j type; do not hide additional queries or side effects inside conversion logic.

## 9. Instantiating Relationships and Nested Objects

When an entity has relationships, SDN also needs to map target nodes and relationship properties. Entities at the other end are instantiated according to the same metadata and constructor rules as the root entity.

Example of a relationship with properties:

```java
import org.springframework.data.annotation.PersistenceCreator;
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

    @PersistenceCreator
    public ActingCredit(Long id, String role, Person actor) {
        this.id = id;
        this.role = role;
        this.actor = actor;
    }
}
```

The `Movie` entity can declare a `Set<ActingCredit> cast` collection. When mapping an appropriate graph, SDN creates the corresponding `Person` and `ActingCredit` instances and attaches them to the movie entity. `@TargetNode` identifies the node object at the other end of the relationship; the remaining fields in the relationship properties class describe data attached to the relationship.

Graphs can contain cycles, such as `Person` linking to `Movie` and `Movie` linking back to `Person`. Therefore, design queries and loaded graphs to match your exact business scope. Avoid assuming an entity always needs to load its entire neighborhood. Use appropriate queries or projections to limit data, especially for collections that can grow very large.

## 10. Constructor and Property Mapping in Custom Queries

For repositories returning entities, SDN manages mapping using entity metadata. For custom queries, the result shape must match the declared return type. For example, returning node `m` fits when the method expects a `Movie` entity; returning expressions such as `m.title` or `count(*)` is better suited to a projection or DTO.

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface MovieRepository extends Neo4jRepository<Movie, String> {

@Query("""
    MATCH (m:Film)
    WHERE m.released >= $year
    RETURN m
    """)
List<Movie> findReleasedSince(@Param("year") int year);
}
```

In this example, the query returns node `m`, allowing SDN to map it to `Movie`. If instead you use:

```cypher
MATCH (m:Film)
WHERE m.released >= $year
RETURN m.title AS title, m.released AS year
```

the result only consists of two scalars. Do not expect SDN to instantiate a full `Movie` entity from a record missing the node and required properties. Define a DTO or projection with components or a constructor matching the returned data, or use an explicit mapper via `Neo4jClient`.

## 11. Common Pitfalls When Instantiating Entities

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Unable to find a suitable constructor | Multiple constructors exist without a marked persistence creator | Mark the constructor with `@PersistenceCreator` |
| Constructor parameter receives null or maps incorrectly | Parameter name does not match persistent property or parameter metadata is missing | Check Java property names and enable `-parameters` |
| Database alias is not recognized | `@Property` name used as constructor parameter name | Use the Java property name and keep the alias in the annotation |
| `final` field is not updated | Property is missing from the constructor and has no wither | Include the property in the constructor or design a wither |
| Mutable field is not populated as expected | Missing suitable setter/constructor or data type cannot be converted | Check metadata, setters, fields, and converters |
| Returned entity is missing relationships | Query does not return the required graph shape or relationship mapping mismatches | Check Cypher, relationship type/direction, and return type |
| DTO cannot be instantiated | Scalar aliases do not match DTO components/constructor | Align names, types, and order in constructor/projection |
| Constructor causes side effects when reading | Business logic or I/O placed inside the persistence constructor | Keep constructors focused on assignment and maintaining object state |

## 12. Checklist for Mapping-Friendly Entity Design

Before using an entity in a repository or custom query, check:

1. The class has `@Node` with the label matching the actual graph.
2. The `@Id` field maps the identifier properly and has a uniqueness constraint if needed.
3. Every property name differing from the field name is declared with `@Property`.
4. The persistence constructor is clearly chosen and parameter names match Java persistent properties.
5. The build preserves parameter names using `-parameters` when reflection is needed.
6. Immutable fields are supplied via constructor or an appropriate wither.
7. Mutable fields have setters or are accessed by SDN via fields according to mapping metadata.
8. Java types are compatible with Neo4j types or have explicit converters.
9. Relationship types, directions, and relationship properties match the graph.
10. Queries return the exact data shape expected by the declared entity/DTO type.

## Conclusion

SDN converts Neo4j data into entities by reading `Record` and `Value`, looking up mapping metadata, converting types, selecting a persistence constructor or factory, and then populating remaining properties via wither, setter, or field access. Constructor parameters must match Java persistent property names; `@Property` specifies the name stored in Neo4j. Use explicit constructors for immutable entities, a no-arg constructor with property population for mutable entities, and canonical constructors for Java records. When queries return entities or DTOs, ensure the result shape matches the target type for accurate and maintainable mapping.
