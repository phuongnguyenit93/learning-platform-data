# Constructors, Factories, and @PersistenceCreator

When Spring Data Neo4j reads a node and converts data into a Java object, the framework needs to know how to create an instance of the entity class. For simple classes, a single constructor is usually sufficient. When a class has multiple constructors, uses an immutable constructor, or provides a static factory method, you need to specify how to instantiate the object for persistence. Spring Data Commons' `@PersistenceCreator` annotation helps Spring Data pick the right constructor or factory method when materializing entities.

This lesson belongs to the **SPRING_DATA_NEO4J** module, where we build a graph data layer using node entities, relationships, repositories, and Cypher. The examples use `Person` and `Movie` to explain how SDN instantiates entities from Neo4j data, how constructors work with property mapping, and how to avoid errors caused by constructor parameters not matching metadata.

## 1. Why Object Instantiation Matters

When calling `repository.findById(...)`, SDN executes the query, receives node data along with the relationships to be mapped, and creates the corresponding Java object. This process is commonly called *object mapping* or *materialization*.

```mermaid
flowchart TD
    A[Repository reads Neo4j data] --> B[Mapping metadata identifies entity and properties]
    B --> C[Select constructor or factory]
    C --> D[Create instance from mapped parameters]
    D --> E[Populate remaining properties if needed]
    E --> F[Return entity to service]
```

The chosen constructor affects:

- Which properties must have data at the moment of object creation.
- How immutable entities are designed with `final` fields.
- Parameter name and type mapping from node or relationship properties.
- How domain model invariants are maintained—for example, ensuring a `Person` always has a valid identifier.

If the chosen constructor has parameters that Spring Data cannot map, reading the entity may fail. If the framework picks the wrong constructor with fewer parameters, some properties may be skipped or have to be populated afterward via setter or field access.

## 2. Spring Data's Constructor Selection Rules

Spring Data Commons provides the shared object mapping mechanism used across Spring Data modules, including SDN. The general rules for selecting a persistence creator are:

1. If the class has only a single constructor, Spring Data can use that constructor without `@PersistenceCreator`.
2. If the class has multiple constructors, mark the constructor intended for persistence with `@PersistenceCreator` to make the selection explicit.
3. If the class uses a static factory method to create objects when reading data, you can mark that factory method with `@PersistenceCreator`.
4. If no persistence creator is specified and the class has a suitable no-arg constructor, Spring Data can use the no-arg constructor and populate writable properties afterward.

When multiple options exist, explicitly declaring a persistence creator avoids relying on the accidental constructor layout of the class. Every entity should have an easily identifiable way to instantiate objects for persistence.

`@PersistenceCreator` resides in the package:

```java
import org.springframework.data.annotation.PersistenceCreator;
```

This is a Spring Data Commons annotation, not a JPA annotation, and it does not belong to SDN's schema package.

## 3. A Single Constructor

For an entity with only one constructor, Spring Data can use that constructor to create instances. For example, `Person` with a business identifier, name, and birth year:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private final String personId;

    private final String name;
    private final Integer born;

    public Person(String personId, String name, Integer born) {
        this.personId = personId;
        this.name = name;
        this.born = born;
    }

    public String getPersonId() {
        return personId;
    }

    public String getName() {
        return name;
    }

    public Integer getBorn() {
        return born;
    }
}
```

Here, the constructor is the sole point of initialization. The `final` fields are assigned upon instance creation, so the entity can maintain immutable state after initialization. `@Id` comes from Spring Data Commons, while `@Node` comes from SDN.

Constructor parameter names must correspond to the property names mapped by Spring Data. In Java, enable the compiler option that preserves parameter names (`-parameters`) so the framework can inspect parameter names via reflection. If the project does not preserve parameter names, you can supply parameter name metadata using Java Beans' `@ConstructorProperties`.

The example above uses `personId` as the ID property. When creating the object in the application, that value must be provided upfront. If using an SDN-generated ID, design the ID type and initialization strategy to account for the ID possibly only being available after the first save.

## 4. Multiple Constructors and @PersistenceCreator

An entity often has convenience constructors for business logic and a full constructor to rehydrate from persistence. In that case, mark the full constructor with `@PersistenceCreator`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private final String personId;

    private final String name;
    private final Integer born;

    @PersistenceCreator
    public Person(String personId, String name, Integer born) {
        this.personId = personId;
        this.name = name;
        this.born = born;
    }

    public Person(String personId, String name) {
        this(personId, name, null);
    }
}
```

The two constructors serve different purposes:

- The three-argument constructor is used by Spring Data to reconstruct the entity from properties read from Neo4j.
- The two-argument constructor is a convenience API for business code when the birth year is not yet known.

If you omit `@PersistenceCreator`, a class with multiple constructors forces constructor selection to depend on Spring Data's fallback rules. Explicit annotation tells readers of the code which constructor is the object creation contract for persistence.

Do not annotate a constructor with fewer parameters merely because it is convenient for the application. Ensure the persistence creator accepts all properties needed for the entity to be in a valid state after reading.

## 5. Static Factory Methods with @PersistenceCreator

Instead of invoking a constructor directly, a class can expose a static factory method to create entities. This is useful when you want the method name to clearly express instantiation intent, or when constructors are kept private/protected to control object creation.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    private final String movieId;

    private final String title;
    private final Integer released;

    private Movie(String movieId, String title, Integer released) {
        this.movieId = movieId;
        this.title = title;
        this.released = released;
    }

    @PersistenceCreator
    public static Movie rehydrate(
            String movieId, String title, Integer released) {
        return new Movie(movieId, title, released);
    }

    public static Movie create(
            String movieId, String title, Integer released) {
        if (movieId == null || movieId.isBlank()) {
            throw new IllegalArgumentException("movieId is required");
        }
        return new Movie(movieId, title, released);
    }
}
```

`rehydrate` is marked as the factory for persistence. `create` is a business factory that can perform validation or apply creation rules. Both return `Movie`, but only `rehydrate` is used by Spring Data to materialize stored data.

A factory method must be static and return the corresponding entity type. Its parameters must map to the entity's properties. Name the method to reflect its purpose, such as `rehydrate`, `fromPersistence`, or `ofStoredState`, avoiding vague or confusing names.

## 6. Mapping Constructor Parameters to Properties

Spring Data needs to know which property each constructor parameter corresponds to. Typically, parameter names and types should match the entity's properties.

| Property in entity | Constructor parameter | Role |
|---|---|---|
| `personId` | `String personId` | Node identifier |
| `name` | `String name` | Person's name |
| `born` | `Integer born` | Birth year, nullable |
| `actingCredits` | `List<ActingCredit> actingCredits` | Mapped relationships if the entity needs to load this relation |

For instance, if a Java property is renamed while the property stored in Neo4j keeps the old name, use mapping metadata such as `@Property` to specify the storage name. The persistence creator's parameter name still needs to match the Java property recognized by the mapping context, rather than arbitrarily using column names or Neo4j property names.

### 6.1. Parameter Names Not Detected

A common issue occurs when constructor parameters show up as `arg0`, `arg1` instead of meaningful names because the compiler did not retain parameter names. Spring Data may fail to map those parameters properly.

With Maven, you can configure the compiler plugin to enable `parameters`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

With Gradle, the corresponding configuration for `JavaCompile`:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['-parameters']
}
```

If `-parameters` cannot be enabled, you can use `@ConstructorProperties` to provide property names in exact parameter order:

```java
import java.beans.ConstructorProperties;

@ConstructorProperties({"personId", "name", "born"})
public Person(String personId, String name, Integer born) {
    this.personId = personId;
    this.name = name;
    this.born = born;
}
```

`@ConstructorProperties` does not replace `@PersistenceCreator` when a class has multiple constructors. One annotation supplies property names for parameters; the other selects the creator that Spring Data uses.

## 7. Constructors and Immutable Entities

Immutable entities have fields that do not change after initialization, typically declared `final` with no setters. This design makes object state easier to reason about and reduces the risk of unintended mutation.

To map immutable entities:

- Pass the properties that need to be restored into the persistence constructor or factory method.
- Ensure parameter names and types match the entity's metadata.
- Let Spring Data create a new instance when an immutable property needs to be updated.
- Do not assume `final` fields can be arbitrarily populated after the constructor runs.

For entities that have some mutable properties, Spring Data can populate them after calling the constructor via property accessors. If a property has no setter, the framework may require field access or a copy mechanism like a wither depending on the class structure. Therefore, the most predictable approach is to include important immutable properties in the constructor.

Example of a wither returning a new instance:

```java
public Person withName(String newName) {
    return new Person(personId, newName, born);
}
```

A wither is not a persistence creator; it is a convention allowing the framework or application code to produce a new copy when an immutable property needs updating. Use it only when your mapping and Spring Data version support that update style.

## 8. Relationships and Object Instantiation

A node entity can contain relationship attributes. If a constructor accepts a relationship property, Spring Data needs the data for that relationship in the mapping result, and the parameter type must match the SDN model.

For example, `Person` can contain a list of `ActingCredit`:

```java
@Node("Person")
public class Person {

    @Id
    private final String personId;

    private final String name;

    private final List<ActingCredit> actingCredits;

    @PersistenceCreator
    public Person(
            String personId,
            String name,
            List<ActingCredit> actingCredits) {
        this.personId = personId;
        this.name = name;
        this.actingCredits = actingCredits;
    }
}
```

A relationship properties class can represent acting roles:

```java
@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    private List<String> roles;

    @TargetNode
    private Movie movie;
}
```

When querying an entity, relationship data is materialized only within the query scope and SDN's relationship loading behavior. Do not assume every relationship across the entire graph is automatically loaded. Design queries or fetch depths appropriate for the data the constructor requires.

If a constructor requires a relationship list but the query does not return the corresponding relationship data, define default values and how mapping handles missing data. For collections, you can design the entity to receive an empty list instead of `null` if the domain model requires it.

## 9. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Cannot instantiate entity when reading from repository | No suitable creator or parameters cannot be mapped | Check constructors, factories, and `@PersistenceCreator` |
| Multiple constructors exist and the wrong one is chosen | Persistence creator not explicitly specified | Annotate the intended constructor or static factory method |
| Parameters appear as `arg0`, `arg1` | Compiler does not retain parameter names | Enable `-parameters` or use `@ConstructorProperties` |
| Property is null after reading | Property is not in the creator and has no suitable write path | Add the property to the creator or provide an appropriate setter/property access |
| Immutable entity is not updated as expected | `final` field cannot be populated post-constructor in the usual way | Add the field to the constructor or design a supported wither/copy constructor |
| Business factory is invoked when reading data | Wrong factory selected or creator metadata is unclear | Annotate only the persistence factory with `@PersistenceCreator` |
| Relationship collection has no data | Query does not load the relationship or mapping mismatches | Check Cypher, fetch depth, and relationship properties types |

When encountering errors, inspect the mapping error message and identify whether the failure occurred during creator selection, parameter mapping, or post-instantiation property population. These three phases have distinct causes and fixes.

## 10. Persistence Creator Design Checklist

- The class has a single constructor or explicitly marks its constructor/factory with `@PersistenceCreator`.
- `@PersistenceCreator` is imported from `org.springframework.data.annotation`.
- Factory methods are static and return the exact entity type.
- Constructor/factory parameter names match Java property names.
- The compiler preserves parameter names with `-parameters`, or `@ConstructorProperties` is declared when needed.
- Required immutable properties are passed through the constructor.
- Remaining properties have an appropriate population mechanism such as setters or field access.
- Needed relationships are within query scope and mapped with corresponding SDN types.
- Constructors/factories preserve domain model invariants and avoid side effects like calling services or writing data.

## 11. Practice Exercises

1. Write a `Person` entity with only one constructor and explain why `@PersistenceCreator` is not required.
2. Add a second convenience constructor, mark the full constructor with `@PersistenceCreator`, and verify that the repository reads the entity properly.
3. Convert the persistence constructor into a static factory `rehydrate`, keep a `create` factory for business logic, and distinguish the roles of the two methods.
4. Disable `-parameters`, observe the parameter mapping error, and fix it via compiler options or `@ConstructorProperties`.
5. Design an immutable entity with relationship properties and identify which data must be loaded before the constructor runs.
6. Create a property excluded from the persistence constructor, then test setter/field access and explain how Spring Data populates properties after instance creation.

Upon completion, you should be able to explain how Spring Data selects a constructor or factory method, why `@PersistenceCreator` matters for classes with multiple creators, and how to ensure accurate parameter mapping. This forms the foundation for consistently restoring Spring Data Neo4j entities from nodes and relationships while upholding the domain model's instantiation rules.
