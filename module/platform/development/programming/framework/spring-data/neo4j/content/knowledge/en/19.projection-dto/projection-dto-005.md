# Dynamic Projections via Repository Method Class Parameter

In Spring Data Neo4j (SDN), a repository method can return an entity, an interface projection, or a DTO. When different use cases require different data shapes from the same query, you do not necessarily have to create multiple nearly identical methods. Dynamic projections let you choose the result type at invocation time via a `Class<T>` parameter.

For example, a directory feature may need the full `Person` for editing, only the name for a compact list, or a DTO containing contact details for another screen. A single generic method can serve these needs by accepting the projection type at call time.

## 1. What is a dynamic projection?

A projection is a selective view over an aggregate/entity. An interface projection exposes only the properties to read; a DTO projection creates a specific data type for the result. With dynamic projections, the projection type is passed into the repository instead of being fixed in the method's return type.

Example general signature:

~~~java
<T> List<T> findByStatus(String status, Class<T> projectionType);
~~~

The `projectionType` parameter determines the data type of each element in the list. The same method can return `Person`, an interface projection, or a DTO, depending on the class passed in.

In SDN, projections also influence which properties and relationships are transferred from Neo4j to the application. Therefore, choosing the right projection can reduce the amount of data read and mapped when an entity has many properties or relationships unnecessary for a given use case.

## 2. Declaring the entity and projection types

Suppose the domain has a `Person` entity:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    @Id
    private String id;

    private String name;

    private String email;

    private String status;

    // Constructors, getters, and setters omitted.
}
~~~

An interface projection that only needs ID and name:

~~~java
public interface PersonNameView {
    String getId();
    String getName();
}
~~~

A DTO record for contact information:

~~~java
public record PersonContactDto(
    String id,
    String name,
    String email
) {}
~~~

Property names in the projection must match properties of the domain entity, for instance `getName()` corresponds to `name`. For DTOs, constructor parameter names must also correspond to the properties to map. Java records fit well because they have a single canonical constructor and clear component names.

## 3. Declaring a repository with Class<T>

A repository can extend `Neo4jRepository` and add a generic method:

~~~java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
    <T> List<T> findByStatus(String status, Class<T> projectionType);
}
~~~

Spring Data recognizes `Class<T>` as a dynamic projection selector parameter when the generic type `T` of `Class<T>` matches the generic type in the method's return type. This parameter is used to select the projection and is not bound as a regular Cypher query parameter.

Place the projection selector parameter at the end of the parameter list so the method signature is easy to recognize and consistent with SDN conventions.

You can invoke the method in three ways:

~~~java
// Fetch the full entity according to the Person model.
List<Person> people = personRepository.findByStatus("ACTIVE", Person.class);

// Fetch only ID and name.
List<PersonNameView> names =
    personRepository.findByStatus("ACTIVE", PersonNameView.class);

// Fetch the contact information DTO.
List<PersonContactDto> contacts =
    personRepository.findByStatus("ACTIVE", PersonContactDto.class);
~~~

All three calls share the `status = ACTIVE` condition, while the returned element types differ. This reduces duplication of methods like `findActivePeople`, `findActiveNames`, and `findActiveContacts` when the underlying query is the same.

## 4. Dynamic projections with interface projections

Interface projections are a good fit when you need a fixed subset of properties from an entity. Spring Data creates a proxy for the interface and forwards getter calls to the projection data.

Dynamic projections can select either closed or open interface projections. With closed projections, the framework knows the accessed properties in advance; open projections are more flexible thanks to SpEL, though harder to optimize for data scope.

Example:

~~~java
public interface PersonNameView {
    String getId();
    String getName();
}
~~~

When calling:

~~~java
List<PersonNameView> result =
    personRepository.findByStatus("ACTIVE", PersonNameView.class);
~~~

SDN uses the projection's accessors to determine the needed data. With closed projections, every accessor maps directly to a known property of the entity. This helps the framework clearly determine which subset of data to load.

You can create nested projections if the domain has an appropriate relationship structure. However, each projection level can introduce additional data to load. Keep the projection structure at the exact depth the use case needs, especially when relationships are numerous.

Open projections using `@Value` and SpEL can compute values based on the target entity. Because the expression can access multiple attributes, property-scope optimization is usually less predictable than with closed projections. If you only need to combine a few fields, consider a default method on an interface projection or a DTO.

## 5. Dynamic projections with DTO classes or records

If you want a return type with a concrete data structure, you can use a class or record instead of an interface. For example, `PersonContactDto` above:

~~~java
List<PersonContactDto> contacts =
    personRepository.findByStatus("ACTIVE", PersonContactDto.class);
~~~

DTO projections do not create proxies. SDN maps data into the DTO's constructor. For a DTO class, provide a single constructor so Spring Data can identify the input properties. If the class has multiple constructors, mark the one to use with `@PersistenceCreator`.

Example DTO class with a designated constructor:

~~~java
import org.springframework.data.annotation.PersistenceCreator;

public class PersonCard {
    private final String id;
    private final String name;

    @PersistenceCreator
    public PersonCard(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() { return id; }
    public String getName() { return name; }
}
~~~

Constructor parameter names must retain name metadata to map properties accurately; for regular Java classes, ensure compilation preserves parameter names (for example, by enabling the `-parameters` option). Java records are usually simpler because component names and the canonical constructor are already explicitly defined.

## 6. Using dynamic projections with custom @Query

Dynamic projections can also be combined with `@Query` methods. The key is that the `RETURN` clause must supply data compatible with the chosen projection type.

For example, a profile screen also needs the number of teams a person belongs to. This is a computed value rather than a property on `Person`, so use a DTO with an extra `teamCount`:

~~~java
public record PersonTeamCountDto(
    String id,
    String name,
    Long teamCount
) {}
~~~

The repository declares a generic method with custom Cypher:

~~~java
import java.util.List;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (person:Person {status: $status})
    OPTIONAL MATCH (person)-[:MEMBER_OF]->(team:Team)
    RETURN person, count(DISTINCT team) AS teamCount
    """)
<T> List<T> findByStatusWithTeamCount(
    @Param("status") String status,
    Class<T> projectionType
);
~~~

When called with `PersonTeamCountDto.class`, SDN uses the `person` node to resolve domain properties and looks up the extra `teamCount` column in the Cypher record. The alias `teamCount` must match the DTO property exactly. With custom queries, DTOs can declare additional simple properties or persistent entity types that the returned record can supply; collections of these types are also supported, whereas maps are not supported as additional properties under this DTO projection mechanism.

~~~java
List<PersonTeamCountDto> profiles =
    personRepository.findByStatusWithTeamCount("ACTIVE", PersonTeamCountDto.class);
~~~

For custom queries with extra computed values, DTO projections are usually more appropriate than interface projections when those values are not properties of the domain entity. Interface projections primarily access properties belonging to the domain type.

## 7. Distinguishing projection-selecting Class<T> from query parameter Class<?>

Spring Data inspects parameters of type `Class` to determine whether one is a dynamic projection selector. If the generic type of `Class<T>` matches the generic return type `T`, that parameter is treated as a projection selector and is unavailable for use in the query or SpEL expressions.

Example dynamic projection selector:

~~~java
<T> List<T> findByStatus(String status, Class<T> projectionType);
~~~

If you want to pass a `Class` object as regular query data, use `Class<?>` so Spring Data does not mistake it for a selector:

`Class<?>` can still be referenced in the query or SpEL expressions. If Cypher needs a value to compare against a property, convert the class to a scalar supported by Neo4j, such as the class name (`categoryType.name` or `categoryType.getName()`), before binding that value. Do not pass a `Class` object directly as a Neo4j property value.

If a method needs both a `Class` parameter for the query and a dynamic projection, declare two separate parameters with distinct roles and generic types; do not use the same parameter for both purposes.

## 8. Common limitations and errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Passed projection is not recognized | Method signature does not use `Class<T>` matching the generic return type | Verify `<T> List<T>` and `Class<T>` use the same `T` |
| `Class` parameter does not appear in Cypher | Spring Data recognized it as a dynamic projection selector | This is expected behavior; use `Class<?>` if the parameter is needed in query/SpEL and convert it to a scalar before binding |
| Projection has no value for a getter | Accessor name does not match domain property or result alias | Check property names and aliases in `RETURN` |
| DTO cannot be instantiated | Multiple constructors exist without specifying the persistence creator | Use a single constructor or `@PersistenceCreator` |
| DTO is missing computed field | Custom query does not return a matching alias or type is unsupported | Add a column with the exact name and compatible type |
| Query returns too much data | Projection has many properties/relationships or is nested too deeply | Narrow the projection and inspect the generated query |
| Using projection on an inherited CRUD method | Method overrides a base repository method and still invokes the base implementation | Create a separate query method instead of overriding a CRUD method just to change the return type |

Dynamic projections only change the result shape and the scope of mapped data. They do not alter business conditions on their own, do not replace authorization, and do not allow clients to arbitrarily request any Java type in the application.

## 9. Safely choosing projection types in the service layer

Do not accept a class name from an HTTP request and load it via reflection to pass directly into a repository. Have the service choose from the projection types supported by the application:

~~~java
public List<PersonNameView> findActiveNames() {
    return personRepository.findByStatus("ACTIVE", PersonNameView.class);
}

public List<PersonContactDto> findActiveContacts() {
    return personRepository.findByStatus("ACTIVE", PersonContactDto.class);
}
~~~

This keeps return types explicit in the service API and restricts which projections may be used. If an endpoint needs multiple response shapes, define separate endpoints or service methods; there is no need to expose the `Class<T>` parameter externally.

## 10. Testing dynamic projections

For each dynamic repository method, test the following cases:

1. Pass `Person.class` and verify the entity has the required properties.
2. Pass an interface projection and verify only the declared getters access the right data.
3. Pass a DTO/record and verify the constructor receives the right properties.
4. With `@Query`, verify aliases of computed values match DTO properties exactly.
5. Test empty results and data with null properties.
6. Verify unneeded relationships are not unexpectedly loaded.

If using a DTO with multiple constructors, test the constructor selected by `@PersistenceCreator`. If the projection has nested relationships, test both the case with no related nodes and the case with multiple related nodes.

## 11. Self-check exercises

1. How does a dynamic projection differ from a fixed projection?
2. Why can `<T> List<T> findByStatus(String status, Class<T> type)` return different entities or projections?
3. What property must interface projection getter names correspond to?
4. When a DTO has multiple constructors, which annotation designates the mapping constructor?
5. Why might `Class<T>` not be bound as a Cypher parameter, and when should `Class<?>` be used?
6. With a custom `@Query` returning an extra `teamCount`, why does the DTO need a property with the exact alias `teamCount`?
7. Why should external clients not be allowed to pass arbitrary class names to select projections?

After completing this lesson, you should be able to design generic repository methods using `Class<T>`, choose entities/interfaces/DTOs at invocation time, understand projection parameter recognition rules, and ensure Cypher results are compatible with Java types. This is an effective way to reuse queries while keeping clear data contracts for each use case.

## References

- [Spring Data Neo4j – Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Commons – Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html)
