# Separating Return Data from Write Entities

## Objectives

After this lesson, you will be able to:

- Explain why an entity used to persist a graph is not necessarily the right data type for read APIs.
- Create interface projections to read only the required properties and relationships.
- Use DTOs or Java records to return selected, transformed, or aggregated data.
- Distinguish between closed projections, open projections, and dynamic projections.
- Map DTOs from derived queries and custom Cypher queries.
- Keep read and write flows separate, while understanding how SDN supports saving via projections when genuinely needed.

## 1. Why separate the read model from the write model?

A domain entity in Spring Data Neo4j (SDN) describes a node along with the relationships managed by the application. The entity typically contains identifiers, properties, and associations required for write business operations.

Meanwhile, a read screen or API often needs only a subset of information. For example, a user list page may only display the name, email, and city name. It does not need all work relationships, groups, followers, and other graph branches of `Person`.

If every query returns the full entity, the application may read a lot of unnecessary data, transfer large payloads over the network, and tightly couple the API to the persistence structure.

You can separate responsibilities into three roles:

| Type | Purpose | Example |
|---|---|---|
| Domain entity | Models managed data used in write operations | Person |
| Projection | Describes a restricted read view over an entity | PersonCard |
| DTO (Data Transfer Object) | Carries return data shaped for a specific use case/API | PersonCardDto |

Projections and DTOs do not replace entities. They help the application select the exact data to return for each operation.

A projection type must be a separate type outside the hierarchy of the projected entity. If you return the entity itself, a superclass of the entity, or an interface implemented by the entity, Spring Data may return the fully materialized entity instead of a restricted projection.

## 2. Interface projections: exposing only the properties to read

An interface projection is an interface that declares accessors for the properties to retrieve. SDN creates a projection proxy backed by the domain object and transfers only the properties or relationships needed for the projection.

Suppose we have the domain entity:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String firstName;
    private String lastName;
    private String email;

    @Relationship(type = "LIVES_IN")
    private City city;

    @Relationship(type = "WORKS_WITH")
    private Set<Person> colleagues = new LinkedHashSet<>();

    @Relationship(type = "FOLLOWS")
    private Set<Person> follows = new LinkedHashSet<>();

    // Constructors, getters, and setters omitted.
}
~~~

The list screen only needs the name and email. We create a projection:

~~~java
public interface PersonListItem {

    String getFirstName();

    String getLastName();

    String getEmail();
}
~~~

The repository can return the projection instead of the entity:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    List<PersonListItem> findByLastName(String lastName);
}
~~~

When calling `findByLastName`, the return type `PersonListItem` tells SDN to provide the properties declared in the interface. The `colleagues` and `follows` relationships do not belong to this projection, so they do not need to be fetched just to serve the list screen.

Accessor names must match the properties of the domain type. `getFirstName()` corresponds to the `firstName` property; `getEmail()` corresponds to the `email` property. A projection is a view of the original entity, so it does not define a new node schema in Neo4j on its own.

### Nested projections for relationships

If the screen also needs the city name, you can declare a nested projection:

~~~java
public interface PersonDetailView {

    String getFirstName();

    String getLastName();

    String getEmail();

    CityView getCity();

    interface CityView {
        String getName();
    }
}
~~~

Repository:

~~~java
Optional<PersonDetailView> findByPersonId(String personId);
~~~

SDN will read the properties of `Person` and the `name` declared in the `City` projection. Other properties of `City` and relationships that do not appear in the projection do not need to be loaded for this view.

Nested projections work well with clearly structured graphs. Each nesting level corresponds to one level of data to read. If you declare too many levels, the query can still expand into a large graph; design projections to match the exact screen or use case.

## 3. Closed and open interface projections

### Closed projection

An interface projection is a closed projection when its accessors point only to properties available on the aggregate root or projected types. Because SDN knows the required properties ahead of time, the framework can optimize the query and transfer only the data needed for the projection.

Example:

~~~java
public interface PersonNameView {

    String getFirstName();

    String getLastName();
}
~~~

This projection requires only two properties. This is the preferred choice when you need a simple and predictable data view.

### Open projection

An open projection uses the `Value` annotation and SpEL to compute values from the target object:

~~~java
import org.springframework.beans.factory.annotation.Value;

public interface PersonGreetingView {

    @Value("#{target.firstName + ' ' + target.lastName}")
    String getDisplayName();
}
~~~

The expression can access properties of `target`. Because the framework cannot know in advance which properties the expression will need, query optimization for the projection is limited.

If the computation only needs accessors already declared, you can use a `default` method to keep the projection closed:

~~~java
public interface PersonNameView {

    String getFirstName();

    String getLastName();

    default String getDisplayName() {
        return getFirstName() + " " + getLastName();
    }
}
~~~

For complex transformations, move the logic into a service or dedicated Spring bean instead of stuffing complex expressions into SpEL.

## 4. DTO projections: returning a custom data structure

A DTO is a class or record that contains only the data a use case needs to pass outward. Unlike an interface projection, a DTO is instantiated as a real object, not an entity-backed proxy.

For example, a screen only needs the full name and email:

~~~java
public record PersonContactDto(
    String firstName,
    String lastName,
    String email
) {
}
~~~

The repository can use the DTO as its return type:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    List<PersonContactDto> findByLastName(String lastName);
}
~~~

For constructor-based DTOs, SDN uses constructor parameter names to determine which properties to fetch. Java records fit very well because the canonical constructor and component names are clearly declared.

If you use a regular DTO class, provide an appropriate constructor. When there are multiple constructors, use the `PersistenceCreator` annotation on the constructor that Spring Data should use to determine the input properties.

Example:

~~~java
import org.springframework.data.annotation.PersistenceCreator;

public class PersonContactDto {

    private final String firstName;
    private final String email;

    protected PersonContactDto() {
        this.firstName = null;
        this.email = null;
    }

    @PersistenceCreator
    public PersonContactDto(String firstName, String email) {
        this.firstName = firstName;
        this.email = email;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getEmail() {
        return email;
    }
}
~~~

In the example, the annotated constructor is the one Spring Data uses to determine the two properties to project. With a Java record that only has a canonical constructor, adding this annotation is usually not necessary.

DTO projections are suitable when:

- The API needs a structure different from the domain entity.
- You need to combine data from multiple nodes into a flat result.
- You need to return counts, scores, statuses, or computed values.
- You want to avoid exposing persistence entities directly to the controller layer.

### How do interface projections and DTOs differ?

| Aspect | Interface projection | DTO projection |
|---|---|---|
| Declaration form | Accessor interface | Class or record |
| Returned object | Entity-backed proxy | Actual DTO instance |
| Nested projection | Can use nested interfaces | Does not support nested projections via DTO mechanism |
| Computed logic | Default method or SpEL | Constructor, method, or service logic |
| Extra properties from custom query | Depends on projection mapping | Can receive extra properties if the query returns matching aliases |
| Common purpose | Partial read view of an entity | Independent data contract for an API/use case |

A DTO is not a new domain entity. It is not persisted as a node just because it shares property names with an entity.

## 5. DTOs with custom Cypher queries

An advantage of DTOs in SDN is that a custom query can return additional properties that do not exist on the domain entity.

Suppose you need to return a user's name, city name, and colleague count. You define a DTO:

~~~java
public record PersonOverviewDto(
    String firstName,
    String lastName,
    String cityName,
    Long colleagueCount
) {
}
~~~

Repository:

~~~java
@Query("""
    MATCH (p:Person {personId: $personId})
    OPTIONAL MATCH (p)-[:LIVES_IN]->(c:City)
    CALL {
        WITH p
        OPTIONAL MATCH (p)-[:WORKS_WITH]->(colleague:Person)
        RETURN count(DISTINCT colleague) AS colleagueCount
    }
    RETURN p.firstName AS firstName,
           p.lastName AS lastName,
           c.name AS cityName,
           colleagueCount
    """)
Optional<PersonOverviewDto> findOverview(
    @Param("personId") String personId
);
~~~

The aliases in `RETURN` must match the DTO properties or components exactly:

- `firstName` matches `firstName`.
- `lastName` matches `lastName`.
- `cityName` matches `cityName`.
- `colleagueCount` matches `colleagueCount`.

`cityName` and `colleagueCount` are data produced by the query, without needing to become properties on the `Person` entity. This keeps the domain model lean while still providing aggregated data to the API.

The example above assumes each `Person` has at most one `City` via the `LIVES_IN` relationship. If a `Person` can be linked to multiple `City` nodes, the query will produce multiple records for that `Person`; in that case, clearly decide whether the DTO should return one `City` or a list of `City` values and design the query accordingly.

### Supported DTO data types

For DTO projections, SDN resolves properties from the domain type first. If the DTO declares additional attributes, the framework looks for corresponding values in the record returned by the query. Property names must match exactly.

Simple types recognized by SDN and persistent entities are supported; collections of these types can also be mapped. `Map` is not supported as a collection projection type under this mechanism.

If the DTO requires a value but the query does not return a matching alias, that value may not be mapped as expected or DTO instantiation may fail. Check constructor/component names and record output together.

## 6. Dynamic projections: choosing the return type at method invocation time

In some cases, the same search criteria need to return several different views. Spring Data supports dynamic projections via a `Class<T>` parameter:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    <T> List<T> findByLastName(
        String lastName,
        Class<T> projectionType
    );
}
~~~

You can call the same method with different types:

~~~java
List<Person> people =
    repository.findByLastName("Nguyen", Person.class);

List<PersonNameView> names =
    repository.findByLastName("Nguyen", PersonNameView.class);

List<PersonContactDto> contacts =
    repository.findByLastName("Nguyen", PersonContactDto.class);
~~~

This reduces the number of finder methods when the filter condition is the same but callers need different return types. Use dynamic projections when the result types all fit the same domain type and underlying query. If each result type requires different joins, aggregations, or Cypher structures, declare separate query methods.

## 7. Keeping read and write flows separate

Projections and DTOs should be treated as data contracts for read operations. When performing a business update, the service should load the domain entity to modify, apply business rules, and then save that entity.

Example of a command DTO receiving an email change request:

~~~java
public record ChangeEmailCommand(
    String personId,
    String newEmail
) {
}
~~~

The service loads the entity and applies the change:

~~~java
@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public void changeEmail(ChangeEmailCommand command) {
        Person person = people.findById(command.personId())
            .orElseThrow(() ->
                new IllegalArgumentException("Person not found")
            );

        person.setEmail(command.newEmail());
        people.save(person);
    }
}
~~~

Here:

- `ChangeEmailCommand` is the input data for the write operation.
- `Person` is the entity used to apply business rules.
- `PersonRepository` saves the entity after modification.
- A read projection or DTO can be used separately to return the result to the controller.

This organization keeps the API independent of the full entity structure. Changes to the domain model also have minimal impact on the read contract as long as the DTO remains unchanged.

## 8. Using projections as a save scope with Neo4jTemplate

In SDN, projections do not only restrict read data. They can also be used as a blueprint for save operations via `Neo4jTemplate`.

Example of a projection that only allows updating name and email:

~~~java
public interface PersonContactWriteView {

    String getFirstName();

    String getLastName();

    String getEmail();
}
~~~

If you already have a domain object to save, you can specify a projection for the save operation:

~~~java
PersonContactWriteView savedView =
    neo4jTemplate.saveAs(person, PersonContactWriteView.class);
~~~

Or start the save operation with the domain type and pass a projection value:

~~~java
public record PersonContactWriteDto(
    String firstName,
    String lastName,
    String email
) {
}

PersonContactWriteDto savedDto =
    neo4jTemplate.save(Person.class).one(contactDto);
~~~

These methods are part of the fluent API of `Neo4jTemplate`. They restrict the properties and relationships updated according to the projection. The `contactDto` variable is a DTO already created with the data to save. Only use this approach when you want explicit control over the write scope at the persistence layer.

There are two important caveats:

1. If you need to update properties of a related node, the projection must include the corresponding association property.
2. Load at least all the data you want to retain when saving. If an existing relationship is not loaded and is absent from the save projection, the save operation may remove that relationship.

Projection interfaces are typically read-only views and cannot be modified directly like a mutable DTO. If you need to modify data, build a domain entity from the projection or use an updatable DTO, then invoke the appropriate save API.

Do not take a partial read projection and call `repository.save` as if it were a complete entity. If you only want to update an independent property, consider a custom Cypher `SET` so that the write scope is defined directly.

## 9. Choosing between projection and DTO per scenario

| Scenario | Suitable choice | Reason |
|---|---|---|
| List needs only a few entity properties | Closed interface projection | Concise declaration; SDN knows the exact properties to read |
| Needs a nested relationship across a few levels | Nested interface projection | Directly expresses the graph structure to read |
| Needs to compute a value from existing accessors | Default method in projection | No extra data needs to be loaded to compute |
| Needs a SpEL expression over target | Open projection | Flexible, though fewer query optimization opportunities |
| API needs flat or aggregated data | DTO/record | Return contract independent of the entity |
| Custom Cypher returns extra computed values | DTO projection | Aliases in the record can supply extra properties |
| Multiple callers need different result types on the same finder | Dynamic projection | Type selected at invocation time |
| Need an intentional partial graph update | Neo4jTemplate save projection or custom Cypher | Explicit control over persistence scope |

## 10. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Projection getter returns null | Accessor name does not match domain property | Match the Java property name and getter |
| Projection does not reduce data as expected | Using an open projection or declaring too many nested accessors | Prefer closed projections and declare only needed fields |
| Nested projection has no data | Domain relationship is not mapped or query does not return enough data | Check mapping and Cypher record output |
| DTO cannot be instantiated | Constructor/component does not match properties or custom query is missing aliases | Check constructor and alias names |
| DTO does not receive aggregated property | Query does not return the exact alias | Use an alias matching the DTO name |
| DTO needs nested projection | Class-based DTOs do not support nested projections like interfaces | Use an interface projection or flatten the DTO |
| Dynamic projection is not recognized | `Class<T>` parameter does not match generic return type | Verify the method signature |
| Saving a projection drops relationships | Save projection omits associations that need to be preserved | Load and include in the projection all data that must be preserved |
| Entity is persisted with missing data | Treating a partially read object as a full entity when calling save | Separate read DTOs and write entities; use save projections intentionally |

## 11. Practice: building a Person list and update API

Create a `Person` entity with properties `personId`, `firstName`, `lastName`, `email`, and a relationship to `City`.

### Read exercise

Create an interface projection:

~~~java
public interface PersonDirectoryItem {

    String getFirstName();

    String getLastName();

    String getEmail();

    CityItem getCity();

    interface CityItem {
        String getName();
    }
}
~~~

Declare the repository:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    List<PersonDirectoryItem> findByLastName(String lastName);
}
~~~

Try calling the repository and verify:

- The result includes name, email, and city name.
- The `colleagues` and `follows` relationships do not appear in the projection contract.
- Modifying the domain entity by adding a property does not force the API to return that property if the projection does not declare it.

### DTO exercise

Create a DTO:

~~~java
public record PersonDirectoryDto(
    String firstName,
    String lastName,
    String cityName
) {
}
~~~

Write a custom query returning aliases `firstName`, `lastName`, and `cityName`. Verify the DTO is instantiated with the correct data.

### Write exercise

Create `ChangeEmailCommand` and a service:

1. Accept `personId` and `newEmail`.
2. Load `Person` via the repository.
3. Update the email according to business rules.
4. Save `Person` inside a transaction.
5. Read it back using `PersonDirectoryItem` to verify the result.

Finally, try adding a new relationship to `Person` and compare the returned data among the entity, projection, and DTO. Explain why each type has a different data scope.

## Conclusion

Projections and DTOs help decouple the read contract from the domain entity used for writes. Interface projections are well suited for restricted views over entities and relationships; DTOs are well suited for flat, aggregated, or custom API structures. Custom queries can supply additional properties to a DTO using aliases that match the attribute names exactly.

Prefer closed projections for simple read queries, use nested projections when you need part of a graph, and use DTOs when the result no longer resembles the entity structure. For write operations, load the domain entity and apply business rules in the service. If you need to save part of a graph intentionally, use the save projection API of `Neo4jTemplate` and ensure all properties and relationships to preserve are included in the save scope.

## References

- [Spring Data Neo4j: Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Commons: Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html)
- [Neo4jTemplate API: save and saveAs](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
