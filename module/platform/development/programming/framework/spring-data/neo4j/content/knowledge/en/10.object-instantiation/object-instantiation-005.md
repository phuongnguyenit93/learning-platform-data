# Mapping Java Records and Objects with Generated Properties

Spring Data Neo4j (SDN) can map nodes to regular Java classes or Java records. Records fit immutable data models well because their components are declared alongside a canonical constructor and have no setters. When an entity has an ID generated during save, SDN needs a way to inject that ID into the immutable object. For records, the standard approach is providing a *wither* method such as `withId`, which returns a new record containing the newly assigned ID.

The key point to remember when working with `save` is keeping the returned object. The input object may still retain `id == null`, whereas the returned object already has the ID. This rule applies to records and immutable entities in general.

## 1. How Does SDN Instantiate Entities?

When reading data, SDN relies on entity metadata to turn nodes, properties, and relationships into Java objects. The process typically involves these steps:

1. Identify labels and mapping metadata from the class annotated with `@Node`.
2. Read the properties and relationships present in the query result.
3. Select a persistence constructor and pass the corresponding values into the constructor.
4. Populate properties not handled by the constructor through an appropriate property access mechanism, such as setters, field access, or withers.
5. Return the instantiated entity.

```mermaid
flowchart TD
    A["Neo4j returns node and relationships"] --> B["SDN reads mapping metadata"]
    B --> C["Read properties and relations"]
    C --> D["Select persistence constructor"]
    D --> E["Create Java object"]
    E --> F["Populate remaining properties via accessor / wither"]
    F --> G["Complete entity"]
```

For Java records, the canonical constructor is the natural instantiation point: each record component corresponds to a constructor parameter. Component names are stored by Java in the record's metadata, enabling Spring Data to map by name. For classes with multiple constructors, mark the constructor used for reading data with `@PersistenceCreator` to make the selection explicit.

## 2. Mapping a Java Record as a Node Entity

Suppose the application manages movies with a title and release year. You can declare a record as follows:

```java
@Node("Movie")
public record Movie(
        @Id @GeneratedValue Long id,
        String title,
        Integer releaseYear) {
}
```

The annotations mean:

- `@Node("Movie")` declares the primary label of the mapped node.
- `@Id` marks the entity's identifier component.
- `@GeneratedValue` instructs SDN to generate the ID using the configured generator.
- `title` and `releaseYear` are regular node properties.

The record automatically provides the canonical constructor, accessors `id()`, `title()`, `releaseYear()`, as well as `equals`, `hashCode`, and `toString` methods. Unlike regular Java classes, record accessors are named after the component without a `get` prefix.

The repository declares the corresponding ID type:

```java
public interface MovieRepository extends Neo4jRepository<Movie, Long> {
}
```

When reading a `Movie` node, SDN creates the record through the canonical constructor. For example, if the node has `id`, `title`, and `releaseYear`, the corresponding values are passed into the constructor to create `Movie`.

## 3. Records with Generated IDs: Using a Wither to Receive the ID

A record is immutable: once created, its components cannot be reassigned. When saving a new record with `id == null`, SDN writes the node and receives the generated ID. To place that ID into the record, declare a wither method:

```java
@Node("Movie")
public record Movie(
        @Id @GeneratedValue Long id,
        String title,
        Integer releaseYear) {

    public Movie withId(Long id) {
        return new Movie(id, title, releaseYear);
    }
}
```

`withId` does not mutate the current record. It creates a new record, preserving `title` and `releaseYear` while setting the passed-in `id`. SDN can use this wither whenever it needs to populate a generated value after a write operation.

Saving the entity and receiving the ID:

```java
Movie input = new Movie(null, "The Graph Journey", 2026);

Movie saved = movieRepository.save(input);
Long generatedId = saved.id();

System.out.println("Generated ID: " + generatedId);
```

`generatedId` is read from `saved`, which is the record returned by the repository. `input` can still have `id == null`, so do not call `input.id()` expecting it to mutate after `save`.

For records, a wither method must return an instance of the same type and preserve all other components. If a new component is added to the record, update the wither to pass that component along when creating the new record. Omitting a component can lose data in the returned object.

## 4. Mapping Relationships in a Record

Record components can be annotated with `@Relationship` to map links to other entities. For example, an actor with a list of movies they acted in:

```java
@Node("Actor")
public record Actor(
        @Id @GeneratedValue Long id,
        String name,
        @Relationship(type = "ACTED_IN", direction = Relationship.Direction.OUTGOING)
        List<Movie> movies) {

    public Actor withId(Long id) {
        return new Actor(id, name, movies);
    }
}
```

`movies` is a relationship collection going from the `Actor` node to `Movie` nodes via the `ACTED_IN` relationship type. Since this relationship has no properties of its own in the example, each element maps directly to `Movie`. If the relation needs data such as character name or billing order, use a `@RelationshipProperties` class with `@TargetNode` to represent relationship properties.

When a record holds a collection, decide clearly how `null` collections should be handled and ensure creation code follows a consistent convention. For example, you can use a compact constructor to normalize the collection:

```java
@Node("Actor")
public record Actor(
        @Id @GeneratedValue Long id,
        String name,
        @Relationship(type = "ACTED_IN") List<Movie> movies) {

    public Actor {
        movies = movies == null ? List.of() : List.copyOf(movies);
    }

    public Actor withId(Long id) {
        return new Actor(id, name, movies);
    }
}
```

A compact constructor normalizes data as soon as the record is created, including when the object is instantiated by SDN from database data. `List.copyOf` produces an unmodifiable collection; use it only if the application intends to enforce this immutability.

## 5. Choosing Generated IDs

`@GeneratedValue` is used on the identifier component. For Neo4j internal IDs, you can use `Long`:

```java
@Node("Movie")
public record Movie(
        @Id @GeneratedValue Long id,
        String title) {

    public Movie withId(Long id) {
        return new Movie(id, title);
    }
}
```

If the ID needs to be more stable when exposed over APIs or shared across multiple systems, you can choose the UUID string generator:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue.UUIDStringGenerator;

@Node("Movie")
public record Movie(
        @Id @GeneratedValue(UUIDStringGenerator.class) String id,
        String title) {

    public Movie withId(String id) {
        return new Movie(id, title);
    }
}
```

With the UUID option, the repository uses `String` as the ID type:

```java
public interface MovieRepository extends Neo4jRepository<Movie, String> {
}
```

In both cases, retrieving the ID after saving stays the same:

```java
Movie saved = movieRepository.save(new Movie(null, "The Graph Journey"));
String publicId = saved.id();
```

The snippet above illustrates the `String` UUID case; with a `Long` ID, use `Long generatedId = saved.id()`. UUIDs are stored as a node identifier property, so a corresponding unique constraint should exist:

```cypher
CREATE CONSTRAINT movie_id IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.id IS UNIQUE;
```

Neo4j internal IDs and element IDs are technical database identifiers, not stable business codes for external systems to hold onto long-term. If you need identifiers durable across data migrations or restores, prefer UUIDs or application-managed business keys.

## 6. Records and Generated Properties Other Than IDs

In SDN, `@GeneratedValue` is intended for the identifier property. Do not place this annotation on every component simply because you want a value auto-generated. For example, `createdAt`, `slug`, or `displayCode` are separate domain properties; clearly define which component is responsible for generating them.

For values generated by the application before saving, you can use a factory or service:

```java
public record Movie(
        @Id @GeneratedValue Long id,
        String title,
        Instant createdAt) {

    public Movie withId(Long id) {
        return new Movie(id, title, createdAt);
    }

    public static Movie draft(String title, Clock clock) {
        return new Movie(null, title, Instant.now(clock));
    }
}
```

The factory accepts `Clock` so time can be tested deterministically. The `createdAt` value already exists before `save`; the wither only adds the SDN-generated ID.

If a value is generated by the database or a Cypher statement, the query must return that value and map it to the appropriate result. Do not assume SDN automatically reloads all database defaults or triggers after `save`.

For logic that must apply consistently before writing multiple entities, consider Spring Data Neo4j callbacks such as `BeforeBindCallback`. Callbacks are suitable for populating or normalizing data before an entity is bound into a write statement. For immutable records, the callback must return a new instance with the updated value; do not mutate components directly.

## 7. Immutable Classes with Constructor Mapping

Java records are not the only option. A regular class can also be immutable if fields are `final`, the constructor receives all data, and a wither exists for generated properties:

```java
@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private final Long id;

    private final String title;

    @PersistenceCreator
    public Movie(Long id, String title) {
        this.id = id;
        this.title = title;
    }

    public Movie(String title) {
        this(null, title);
    }

    public Movie withId(Long id) {
        return new Movie(id, title);
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

`@PersistenceCreator` indicates which constructor SDN should use to instantiate the entity when reading data. When a class has multiple constructors, this annotation prevents unintended constructor selection. The selected constructor must accept all values the application expects to initialize; parameters must map to corresponding property names.

Compared to a regular class, records reduce boilerplate and express an immutable data model clearly. Classes remain useful when inheritance is needed, complex constructor APIs must be controlled, or libraries require a specific class structure.

## 8. Name and Data Type Mapping Rules

By default, a record component name maps to a property with the same name. Use `@Property` when the name in Java differs from the name stored in Neo4j:

```java
@Node("Movie")
public record Movie(
        @Id @GeneratedValue Long id,
        @Property("display_title") String title,
        Integer releaseYear) {

    public Movie withId(Long id) {
        return new Movie(id, title, releaseYear);
    }
}
```

The `title` component in Java maps to the `display_title` property on the node. The component name is still used in the record's constructor and accessor.

Java types must be compatible with Neo4j property types or have an appropriate converter. Numbers, strings, booleans, date/time types, and collections of supported types usually map directly. For custom domain types, declare appropriate conversions and test both reading and writing. Do not assume an arbitrary Java object will automatically persist as a Neo4j property.

## 9. Common Errors

| Error | Cause | Resolution |
|---|---|---|
| Record is saved, yet the input object's ID component stays `null` | Records are immutable and SDN returns a new instance after generating the ID | Use the result returned from `save` |
| No ID after saving a record | Missing `@GeneratedValue` or missing a suitable wither for the generated ID | Declare the generator and `withId` returning a new record |
| Wither loses data | Creating a new record while omitting other components | Copy all components, replacing only the value being updated |
| SDN picks an unintended constructor | Class has multiple constructors without specifying the persistence constructor | Put `@PersistenceCreator` on the intended constructor |
| Property name mismatches existing data | Java component name differs from Neo4j property name | Use `@Property` for explicit mapping |
| Using `@GeneratedValue` for `createdAt` or other business properties | Confusing identifier generators with domain data generation | Generate values in a factory/service, callback, or query returning the result |
| Calling JavaBean-style getters on a record | Records use accessors named after the component | Use `movie.id()` and `movie.title()` |

## 10. Testing Record Mapping

Have integration tests with a real Neo4j instance or Testcontainers to verify both writing and reading records. Example:

```java
@Test
void savesAndReadsMovieRecordWithGeneratedId() {
    Movie input = new Movie(null, "The Graph Journey", 2026);

    Movie saved = movieRepository.save(input);

    assertThat(saved.id()).isNotNull();
    assertThat(input.id()).isNull();

    Movie loaded = movieRepository.findById(saved.id()).orElseThrow();
    assertThat(loaded.title()).isEqualTo("The Graph Journey");
    assertThat(loaded.releaseYear()).isEqualTo(2026);
}
```

This test verifies two things: the ID is present on the returned record, and the input record stays unchanged because of immutability. It also verifies reading via constructor mapping. If using UUIDs, adjust the ID type and assert the ID string is non-empty. If the record has relationships, add assertions that target nodes and relationships are read accurately according to the mapping.

## 11. Self-Check

1. Why do Java records fit Spring Data's constructor-based mapping well?
2. What roles do `@Id` and `@GeneratedValue` play on a record component?
3. Why does a record need a wither such as `withId` when the ID is generated upon writing?
4. Why must you keep the result returned from `repository.save()`?
5. When a class has multiple constructors, what problem does `@PersistenceCreator` solve?
6. Should `@GeneratedValue` be used for a `createdAt` property? Suggest a better way to generate that value.
7. When a Java component name differs from the Neo4j property name, which annotation supports the mapping?
8. What should an integration test verify to prove a record is written and read properly?

Once you grasp constructor mapping, record components, withers, and ID generation strategies, you can build clean immutable entities, read data accurately from Neo4j, and retrieve auto-generated identifiers from the object returned by Spring Data Neo4j.
