# Closed and Open Interface Projections

In Spring Data Neo4j (SDN), an interface projection allows returning a selected view from an entity, rather than always loading and passing the entire aggregate root to the caller. Interface projections are implemented by SDN as runtime proxies; the interface's getters access properties on the target entity.

There are two forms to distinguish. A **closed projection** only declares accessors corresponding to known properties of the entity. Because SDN knows in advance the dataset the projection needs, the framework can optimize the query and restrict the properties or relationships loaded. An **open projection** uses `@Value` along with SpEL to compute new properties from the target object. Because the expression can access any property, SDN cannot safely rely on the getter list to narrow down data the way it does with a closed projection.

## 1. What are interface projections used for?

Suppose a `Person` entity has many pieces of data: identifier, name, email, phone number, address, and various relationships. A list screen only needs the name and email. If the repository always returns `Person`, the application layer receives the full entity along with the graph mapped according to the query and mapping metadata, even though the screen only uses two fields.

A projection describes the exact view the use case needs:

```java
import java.util.Optional;

public interface PersonContact {

    String getFirstName();

    String getLastName();

    Optional<String> getEmail();
}
```

The repository can return the projection instead of the entity:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    List<PersonContact> findByLastName(String lastName);
}
```

When calling `findByLastName`, Spring Data creates a `PersonContact` proxy for each result. Calls to `getFirstName()` are forwarded to the `firstName` property of the target entity; `getEmail()` reads the `email` property. An interface projection is a return type describing the data to read, not a new node entity in Neo4j.

## 2. Closed projection: accessors match entity properties

An interface is a closed projection when all of its accessors match properties present in the domain type. For example:

```java
public interface PersonName {

    String getFirstName();

    String getLastName();
}
```

The getters only reference two known properties of `Person`. SDN can determine in advance what the projection needs and optimize query execution. In SDN, projections directly influence which properties and relationships are transferred from the database to the application; this benefit is especially noticeable when an entity has many properties or the graph has many relationship branches that the current use case does not need.

Example domain entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String personId;

    @Property("first_name")
    private String firstName;

    @Property("last_name")
    private String lastName;

    private String email;

    private String phoneNumber;

    @Relationship(type = "HAS_ADDRESS")
    private Address address;

    public String getFirstName() { return firstName; }
    public String getLastName() { return lastName; }
    public String getEmail() { return email; }
}
```

In the nested projection example below, `Address` is a node connected to `Person` via the `HAS_ADDRESS` relationship and has the properties `city` and `country`.

The projection still uses Java property names (`getFirstName`, `getLastName`), even though the names stored in Neo4j are `first_name` and `last_name` respectively. SDN uses the entity's `@Property` metadata to map the database property names accurately. Do not name getters after Cypher key names if those names differ from the domain type's persistent properties.

### Why can closed projections be faster?

When only two properties are needed, restricting the data read can reduce:

- The number of properties fetched and converted from Neo4j.
- The number of relationships that need to be expanded or mapped if the projection does not request them.
- The amount of objects created and data transferred over the driver.
- Memory required in the application layer when processing large lists.

The actual improvement depends on the graph structure, the query, and the SDN version. Projections do not replace indexes, result limits, or good query design; they help describe the exact data a use case needs.

## 3. Nested closed projections: selecting data across multiple levels

Closed projections can be nested to fetch only part of the information from complex properties or relationships. For example, a profile screen only needs the person's name and the city of the address:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Address")
public class Address {

    @Id
    private String addressId;

    private String city;

    private String country;
}
```

Multi-level projection:

```java
public interface PersonProfile {

    String getFirstName();

    String getLastName();

    AddressSummary getAddress();

    interface AddressSummary {
        String getCity();
        String getCountry();
    }
}
```

When `getAddress()` is called, the projection returns a nested proxy for the `address` property; the getters of `AddressSummary` only read `city` and `country`. This keeps the result structure close to the domain graph while still limiting the exposed data.

For relationships, the same principle applies: nested projections must point to properties/relationships present in the domain type, and declare only the getters truly needed. SDN supports multi-level projections; relationship properties are also taken into account when applying projections.

Avoid creating overly deep nested projections or traversing cyclic relationships in the graph. SDN limits query generation to avoid infinite projection loops, but an overly broad projection design can still produce complex queries and load a lot of data.

## 4. Open projection: computing properties with `@Value` and SpEL

An open projection allows declaring an accessor that does not directly correspond to a property stored on the entity. Use `@Value` to compute a value from the target object (`target`):

```java
import org.springframework.beans.factory.annotation.Value;

public interface PersonDisplayFromAccessors {

    String getFirstName();

    String getLastName();

    @Value("#{target.firstName + ' ' + target.lastName}")
    String getFullName();
}
```

`getFullName()` does not require the entity to have a `fullName` property. Spring evaluates the SpEL expression when the accessor is invoked; `target` is the projection's target entity. This is an open projection because the expression can reference any property of `target`, including properties that do not appear as getters in the interface.

Open projections are suitable for small transformations, such as concatenating names or formatting a display value. However, because SpEL can access the entire `target`, SDN cannot rely on the declared accessors to restrict the query like a closed projection. If the main goal is to reduce read data, prefer a closed projection.

## 5. Using default methods when only combining existing accessors

Not every computation requires `@Value`. If a new value is formed solely from already declared accessors, you can use a default method:

```java
public interface PersonDisplay {

    String getFirstName();

    String getLastName();

    default String getFullName() {
        return getFirstName() + " " + getLastName();
    }
}
```

The data accessors remain `getFirstName()` and `getLastName()`. `getFullName()` delegates to those accessors to compute the result, without needing to access any other properties on `target`. Therefore, the projection retains its closed nature and still benefits from optimization based on the known property set.

Choose the simplest approach:

| Need | Suitable approach |
| --- | --- |
| Only retrieve existing properties | Closed projection |
| Compute a value from existing accessors | Default method in a closed projection |
| Use SpEL to access `target` or invoke logic outside the interface | Open projection with `@Value` |
| Long or reusable business logic | Dedicated service or Spring bean |

## 6. Using Spring beans in open projections

When an expression becomes complex, avoid writing all the logic inside a SpEL string. You can move the processing to a Spring bean and invoke the bean from `@Value`:

```java
import org.springframework.stereotype.Component;

@Component
public class PersonFormatter {

    public String format(Person person) {
        return person.getLastName() + ", " + person.getFirstName();
    }
}
```

```java
import org.springframework.beans.factory.annotation.Value;

public interface PersonDisplay {

    @Value("#{@personFormatter.format(target)}")
    String getDisplayName();
}
```

SpEL invokes the `personFormatter` bean and passes the target entity via the `target` variable. This makes the Java logic easier to test and reuse. However, the projection is still an open projection: the bean can read any property on the entity, so do not expect SDN to load only the properties declared via getters.

Methods of an open projection can also accept parameters. Those parameters can be accessed via the `args` array in SpEL:

```java
import org.springframework.beans.factory.annotation.Value;

public interface PersonGreeting {

    @Value("#{args[0] + ' ' + target.firstName + '!'}")
    String getGreeting(String prefix);
}
```

In the example, `args[0]` is the `prefix` value passed into `getGreeting`. Keep expressions short and readable; if the logic has many branches or business dependencies, move it to a bean or service.

## 7. Handling nullable properties

Projection interface getters can use nullable wrappers to represent missing data:

```java
import java.util.Optional;

public interface PersonContactNullable {

    String getFirstName();

    Optional<String> getEmail();
}
```

If the `email` property has a value, the getter returns an `Optional` containing the data; if the property does not exist or is null, the getter returns `Optional.empty()`. Spring Data documentation also lists other wrappers such as Guava `Optional`, Scala `Option`, and Vavr `Option`; check your dependencies and version before choosing them.

Using a wrapper makes it clear to callers that the property is optional. For required data, still validate in the business layer and protect data integrity in the database whenever possible.

## 8. Limitations to understand before using projections

**A projection must be outside the entity's type hierarchy.** According to Spring Data rules, if a repository method returns a superclass or an interface implemented by the entity, the result is the fully materialized entity, not a projection. To create a projection, declare a separate interface describing only the accessors to read.

**Accessors must match domain type properties.** For closed projections, `getFirstName()` corresponds to the Java property `firstName`. If a property in Neo4j is aliased via `@Property`, the entity's mapping metadata handles the database name. A projection cannot invent arbitrary properties simply by adding a new getter; computed getters require a default method or `@Value`.

**Do not use a projection interface as an entity for direct updates.** An interface projection is a read proxy backed by the target entity. If you need to modify data, load the appropriate entity, update the entity, and save it via the repository/template. SDN has a mechanism to save projections via `Neo4jTemplate`, but you must understand that the projection acts as a blueprint for which fields/relationships are written and you must load all data that needs to be preserved to avoid unintentionally removing relationships.

**Do not arbitrarily override CRUD methods to change the return type.** Inherited methods like `findById` may continue calling the base implementation instead of becoming projection query methods just by changing the return type. Create a separate query method with an appropriate name or use `@Query` according to SDN rules.

**Open projections carry broader data dependency costs and risks.** SpEL can access properties outside the interface. Keep expressions short, avoid side effects, and do not issue additional queries inside getters. If complex logic is needed, use a dedicated service or bean.

## 9. Choosing closed or open projection?

| Criterion | Closed projection | Open projection |
| --- | --- | --- |
| Declaration style | Getters matching domain type properties | Getters can compute via `@Value`/SpEL |
| Required property set known in advance | Yes | Uncertain, since expressions can access `target` more broadly |
| Query optimization for selected properties | Possible | Cannot safely apply the same optimization |
| Computation logic | Default methods based on declared accessors | SpEL, method arguments, or Spring beans |
| Best suited for | List read APIs, lean detail screens, stable responses | Quickly computed display values from an entity or small formatter integration |

Decision examples:

- List screen only needs name and email: use the `PersonContact` closed projection.
- Need to concatenate `firstName` and `lastName`: add a default method to the closed projection.
- Need to call a formatter to build a display label from multiple `target` fields: use an open projection or move the formatter to a service.
- Need statistics queries, aggregates, or a DTO with fields not belonging to the entity: consider a DTO projection or custom query instead of forcing logic into an interface projection.

## 10. Verifying projections in an application

When adding a projection, check both its contents and the executed query:

1. Closed projection getters match persistent properties in the domain type.
2. Nested getters point to properties or relationships actually present in the mapping.
3. Optional properties are declared with an appropriate nullable type such as `Optional<T>`.
4. Open projections contain only short expressions, with no side effects or hidden queries.
5. Repository methods do not accidentally override CRUD methods expecting to change the return type.
6. Integration tests verify that projection results are accurate and do not omit needed relationships.
7. For large queries, inspect the query/execution plan and compare loaded data between the full entity and the closed projection.

## Conclusion

Closed projections are the preferred choice when you need a well-defined set of properties: getters match domain type properties and SDN can optimize queries for that dataset. Open projections use `@Value`/SpEL to compute new properties from `target`, but because expressions can access any property, they do not share the same optimization capability. If you only need to compute values from declared accessors, use a default method to keep the projection closed; if the logic is complex, move it to a Spring bean or service. Choosing the right projection type keeps APIs clear, limits unnecessary data, and keeps Neo4j mappings maintainable.

## References

- [Spring Data Neo4j 8.2.0 — Projections](https://docs.spring.io/spring-data/neo4j/reference/repositories/projections.html)
- [Spring Data Neo4j 8.2.0 — Projection mapping specifics](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j 6.2.5 — Closed and Open Projections](https://docs.spring.io/spring-data/neo4j/docs/6.2.5/reference/html/)
