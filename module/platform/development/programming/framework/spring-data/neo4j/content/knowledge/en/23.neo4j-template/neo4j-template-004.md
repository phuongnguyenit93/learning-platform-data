# Fluent Find: Choosing Domain Type, Projection, and Terminal Result

## Lesson Objectives

`Neo4jTemplate` provides a fluent search API that lets an application describe a read operation step by step: select the root entity type, select a result type if a projection is needed, add query criteria, and choose how to retrieve results. This style is useful when a service needs to query multiple entity types without creating a separate repository for each type.

This lesson focuses on the three decisions in fluent find:

1. **Domain type:** which node entity is the root of the read operation?
2. **Projection type:** does the application need to return the full entity or a smaller view of the data?
3. **Terminal operation:** do you need all results, zero or one result, or a nullable value?

You will practice the chain `find(...).as(...).matching(...).all()`, understand the difference between `one()` and `oneValue()`, and avoid confusing `one()` with fetching the first element.

## 1. What problem does fluent find solve?

Repositories are suitable when the application wants a stable contract per aggregate or entity. However, an aggregating service may need to read multiple node types, or choose different projections depending on the business flow. `Neo4jTemplate` lets you perform these operations directly without creating a repository just for a single query.

For example, an admin screen needs:

- A list of active customers.
- A customer summary by email.
- A projection list containing only name and email.

All of these queries start from the `Person` node, but the data type the application receives back can differ. Fluent find expresses this within a single chain of operations.

```java
List<Person> people = neo4jTemplate
        .find(Person.class)
        .all();
```

`find(Person.class)` starts the operation with the `Person` domain type. With no additional condition, `all()` fetches all entities of that type. For large datasets, add filter conditions and consider pagination or result limits instead of loading all nodes.

## 2. Choosing the domain type with find(Class)

`find(Class<T> domainType)` is the starting point of fluent find. The passed type is the **source domain type** that SDN uses to understand the graph structure to map.

Example entity:

```java
@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    private String email;

    private String status;

    // Constructors, getters, and setters omitted.
}
```

Starting the query:

```java
FluentFindOperation.ExecutableFind<Person> findPerson =
        neo4jTemplate.find(Person.class);
```

The domain type tells SDN:

- Which node label to map, here `Person`.
- Which Java properties belong to the entity.
- Which relationships are declared on the entity and how to map them.
- The metadata needed to convert graph data into Java objects.

Choose the true root entity of the data. If you want to find `Person` nodes, start with `find(Person.class)`; if you want to find `Order` nodes, start with `find(Order.class)`. Do not use a DTO as the domain type just because that is what the controller wants to return.

When you need to read multiple entity types, each operation can start with its corresponding domain type. This is one of the main benefits of the template in modules with many node types.

## 3. Choosing the result type with as(Class)

By default, fluent find maps results to the selected domain type itself. When the application only needs a subset of data, use `as(Class<R> resultType)` to choose a projection type.

For example, a list screen only needs name and email:

```java
public interface PersonSummary {

    String getName();

    String getEmail();
}
```

Projection read operation:

```java
List<PersonSummary> summaries = neo4jTemplate
        .find(Person.class)
        .as(PersonSummary.class)
        .all();
```

The two types in the chain have distinct roles:

- `Person.class` is the source domain type, defining the node and mapping metadata.
- `PersonSummary.class` is the result type, defining the view that the application receives.

There is no need to create a new Neo4j entity just for a projection. Interface projections are backed by Spring Data proxies based on the source entity; getters such as `getName()` and `getEmail()` must correspond to properties that the domain type can map.

### Interface projection and DTO projection

Interface projections are suitable for a read-only view with getters pointing to entity properties:

```java
public interface PersonCard {

    String getName();

    String getEmail();
}
```

DTOs are suitable when the application needs a concrete data type to pass across layers or return from an API:

```java
public record PersonCardDto(
        String name,
        String email
) {
}
```

You can select a DTO in fluent find:

```java
List<PersonCardDto> cards = neo4jTemplate
        .find(Person.class)
        .as(PersonCardDto.class)
        .all();
```

For entity-based projections, property names in the projection must match the Java property names of the domain model. If the entity uses `@Property("full_name")` on the Java field `fullName`, the projection should use `getFullName()` or record component `fullName`, not the physical property name `full_name`.

Projections limit the data transferred back to the application, especially when an entity has many properties or relationships unused by a particular screen. Design projections around each use case's needs, avoiding an overly broad projection used everywhere.

## 4. Adding conditions with matching

After choosing the domain type and projection, you can add conditions using `matching(...)`. Fluent find supports a query string with a parameter map, or a `Statement` built with Cypher-DSL.

Using Cypher-DSL helps build structured conditions and attach parameter values without directly concatenating input data into a Cypher string.

Example of finding people with status `ACTIVE`:

```java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Statement;

Node person = Cypher.node("Person").named("p");

Statement activePeopleQuery = Cypher.match(person)
        .where(person.property("status")
                .isEqualTo(Cypher.parameter("status", "ACTIVE")))
        .returning(person)
        .build();

List<Person> activePeople = neo4jTemplate
        .find(Person.class)
        .matching(activePeopleQuery)
        .all();
```

Here:

- `Cypher.node("Person").named("p")` describes the node and alias used in the statement.
- `Cypher.parameter("status", "ACTIVE")` creates a named parameter with its value.
- `matching(activePeopleQuery)` supplies the statement to the find operation.
- `all()` executes and returns the list of matching entities.

You can combine conditions with projections:

```java
List<PersonSummary> activeSummaries = neo4jTemplate
        .find(Person.class)
        .as(PersonSummary.class)
        .matching(activePeopleQuery)
        .all();
```

In this case, SDN still uses `Person`'s metadata as the domain type to map the graph, but converts the results to `PersonSummary`.

If using string queries, `matching(String query, Map<String, Object> parameters)` accepts the query string and a parameter map. Pass dynamic values via the parameter map. Avoid concatenating strings from requests directly into Cypher, as this can break syntax and introduce injection risks.

## 5. Choosing the right terminal operation

Fluent find only executes the query when a terminal operation is called. The terminal operation determines how result multiplicity is represented.

| Terminal operation | Return type | Meaning |
|---|---|---|
| `all()` | `List<T>` | Fetch all matching results; non-null list |
| `one()` | `Optional<T>` | Require zero or exactly one result |
| `oneValue()` | `T` or null | Require zero or exactly one result, without Optional |

### Fetching all results with all()

Use `all()` when the query may return multiple entities:

```java
List<Person> people = neo4jTemplate
        .find(Person.class)
        .matching(activePeopleQuery)
        .all();
```

If no matching nodes exist, the result is an empty list. There is no need to wrap `List` in `Optional`.

### Fetching zero or one result with one()

Use `one()` when the query condition has a uniqueness rule, such as looking up by ID or by an email guaranteed to be unique:

```java
Node person = Cypher.node("Person").named("p");

Statement personByEmail = Cypher.match(person)
        .where(person.property("email")
                .isEqualTo(Cypher.parameter("email", "an@example.com")))
        .returning(person)
        .build();

Optional<Person> result = neo4jTemplate
        .find(Person.class)
        .matching(personByEmail)
        .one();
```

Results:

- No matching node: `Optional.empty()`.
- Exactly one node: `Optional.of(person)`.
- More than one node: SDN throws `IncorrectResultSizeDataAccessException`.

Therefore, `one()` does not mean taking the first element of a list. It asserts the query contract of at most one result. If email must be unique, enforce that rule with a uniqueness constraint in Neo4j rather than relying solely on code assumptions.

### Using oneValue() when you want a nullable value

`oneValue()` also requires at most one result, but returns the entity directly or `null`:

```java
Person personValue = neo4jTemplate
        .find(Person.class)
        .matching(personByEmail)
        .oneValue();

if (personValue == null) {
    // No matching person found.
}
```

Choose `one()` if the application uses `Optional` to express absence. Choose `oneValue()` when the caller's contract uses null. Both throw an error if the query returns more than one result.

## 6. Do not confuse one() with fetching the first element

Fluent find has the terminal operations `all()`, `one()`, and `oneValue()`. There is no `first()` terminal operation in this API.

If business logic wants to retrieve the newest person, you must explicitly define the ordering and limit the result in the query. Only after the query has limited results to at most one row is `one()` appropriate.

Example query idea:

```cypher
MATCH (p:Person)
WHERE p.status = $status
RETURN p
ORDER BY p.createdAt DESC, p.id ASC
LIMIT 1
```

`ORDER BY` defines which person takes priority; `LIMIT 1` restricts the result to at most one node. The secondary key `id` keeps the order deterministic if multiple people share the same creation timestamp.

If you omit `ORDER BY`, do not assume the first node will always be the same across executions. If you omit `LIMIT 1` and call `one()` on a condition with multiple results, SDN will throw an error instead of picking one node automatically.

## 7. Complete example in a service

You can group fluent find operations in a service sharing `Neo4jTemplate`:

```java
@Service
public class PersonLookupService {

    private final Neo4jTemplate neo4jTemplate;

    public PersonLookupService(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    public List<PersonSummary> findActivePeople() {
        Node person = Cypher.node("Person").named("p");

        Statement query = Cypher.match(person)
                .where(person.property("status")
                        .isEqualTo(Cypher.parameter("status", "ACTIVE")))
                .returning(person)
                .build();

        return neo4jTemplate
                .find(Person.class)
                .as(PersonSummary.class)
                .matching(query)
                .all();
    }
}
```

The service does not need a separate repository for this query. It picks the source entity `Person`, picks the projection `PersonSummary`, applies the condition, and returns the list.

For read operations in a read-only business flow, you can place the service method in a read-only transaction:

```java
@Transactional(readOnly = true)
public List<PersonSummary> findActivePeople() {
    // Build the statement and call fluent find as in the example above.
}
```

If the service combines reads and writes, use a transaction matching the entire business operation. Fluent find is only a way to build read operations; it does not replace the transaction manager or decide transaction boundaries on its own.

## 8. Choosing domain type and projection by use case

Some common scenarios:

| Use case | Domain type | Projection | Terminal |
|---|---|---|---|
| Read a person's full profile by ID | `Person.class` | No `as()` needed | `one()` |
| Display a list of names and emails | `Person.class` | `PersonSummary.class` | `all()` |
| Find people by status | `Person.class` | Entity or summary | `all()` |
| Find a person by unique email | `Person.class` | Entity or summary | `one()` |
| Read a single nullable value for legacy code | `Person.class` | Entity | `oneValue()` |
| Pick the newest person | `Person.class` | Entity or summary | Query with `ORDER BY` and `LIMIT 1`, then `one()` |

Choose the domain type based on the root node to map. Choose the projection based on the data the caller needs. Choose the terminal operation based on query cardinality. These three decisions are independent of each other and should be expressed clearly in code.

## 9. Fluent find and other data access APIs

`Neo4jTemplate` sits between repositories and Neo4j Client among SDN abstractions:

- **Repository:** suitable for aggregate-oriented data access contracts and frequently used queries.
- **Neo4jTemplate:** suitable for dynamic entity-style operations, projections, and services needing a shared read/write API across multiple domain types.
- **Neo4jClient:** suitable when you need direct control over records and custom mapping via a mapper.

If the result needs to be hydrated into an entity or an entity-based projection, fluent find leverages SDN's mapping metadata. If a query returns a completely custom record structure unlike any domain model, `Neo4jClient` with `fetchAs(...).mappedBy(...)` may be more appropriate because the application defines how each record is converted into an object.

Do not use fluent find just because the method chain looks shorter. Choose the abstraction that matches the data shape and level of mapping control required by the use case.

## 10. Testing domain type, projection, and terminal operations

An integration test should verify both the returned data and the cardinality contract:

```java
@DataNeo4jTest
class PersonFluentFindTest {

    @Autowired
    private Neo4jTemplate neo4jTemplate;

    @Test
    void shouldReturnPersonSummaryProjection() {
        // Create and save several Person entities with different statuses.
        // Build a Statement filtering by status = ACTIVE.
        // Call find(Person.class).as(PersonSummary.class)
        //     .matching(statement).all().
        // Assert that only ACTIVE people are returned.
        // Assert that the projection contains name and email.
    }

    @Test
    void shouldReturnOptionalForUniqueMatch() {
        // Create exactly one Person with the target email.
        // Call find(Person.class).matching(statement).one().
        // Assert that the Optional contains that Person.
    }
}
```

Additional cases to cover:

1. `all()` returns an empty list when no nodes match.
2. `one()` returns `Optional.empty()` when there are no results.
3. `one()` returns the entity when there is exactly one result.
4. `one()` throws `IncorrectResultSizeDataAccessException` when there are multiple results.
5. `oneValue()` returns null when not found and throws an error when there are multiple results.
6. Projections only expose declared properties.
7. Conditions passed via parameters do not alter query syntax.
8. Queries selecting a first element have explicit `ORDER BY` and `LIMIT`.

Tests should use a real Neo4j instance or Testcontainers/Test Harness suitable for the project to verify Cypher-DSL, transactions, and mapping together. Testing a method chain with mocks does not prove that Neo4j returns data with the right structure.

## 11. Common pitfalls

| Pitfall | Cause | Resolution |
|---|---|---|
| Using a DTO as the domain type in `find(...)` | Confusing source type with result type | Use the entity in `find`, DTO/interface in `as` |
| Omitting `as()` while expecting a projection | Default result type is the domain type | Declare `as(Projection.class)` |
| Projection getter does not match property | Getter name does not correspond to Java property | Cross-check domain model and mapping |
| Using `one()` for multi-result queries | `one()` requires at most one record | Use `all()` or explicitly limit the query |
| Thinking `one()` takes the first row | Confusing cardinality check with result limiting | Use `ORDER BY` and `LIMIT 1` if picking the first |
| Using `oneValue()` without null checks | Ignoring the not-found case | Handle null or use `one()` |
| Passing input data via Cypher string concatenation | Not using parameter binding | Use Cypher parameters or Cypher-DSL |
| Using overly broad projections | Transferring unnecessary properties/relationships | Create projections per use case |
| Using `all()` on very large datasets | Loading all results into memory | Add conditions, limits, or an appropriate pagination strategy |
| Using template for completely custom record queries | Domain mapping is no longer the main goal | Consider `Neo4jClient` and a custom mapper |

## 12. Self-check

1. What does `find(Person.class)` specify in fluent find?
2. What is the difference between the domain type and the projection type?
3. What part of the operation does `as(PersonSummary.class)` change?
4. What argument forms can `matching(...)` accept to add query conditions?
5. What does `all()` return when there are no results?
6. Why does `one()` throw `IncorrectResultSizeDataAccessException` if there are multiple results?
7. How does `one()` differ from `oneValue()` in representing the not-found case?
8. Why is `one()` not an operation to fetch the first element?
9. When should `Neo4jClient` be used instead of fluent find?
10. How can you reduce the amount of data hydrated for a read-only screen?

Write a service using `Neo4jTemplate` to find `Person` by status. First return `List<Person>`, then add an interface projection containing only name and email. Next, write a query by email using `one()` and test three cases: zero results, exactly one result, and multiple results. Finally, simulate a "get newest person" requirement using `ORDER BY` with a unique tie-breaker key and `LIMIT 1`, and verify that `one()` receives at most one result.

## References

- [Spring Data Neo4j — FluentFindOperation API](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/org/springframework/data/neo4j/core/FluentFindOperation.html)
- [Spring Data Neo4j — FindWithProjection API](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/org/springframework/data/neo4j/core/FluentFindOperation.FindWithProjection.html)
- [Spring Data Neo4j — FindWithQuery API](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/org/springframework/data/neo4j/core/FluentFindOperation.FindWithQuery.html)
- [Spring Data Neo4j — TerminatingFind API](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/org/springframework/data/neo4j/core/FluentFindOperation.TerminatingFind.html)
- [Spring Data Neo4j — Neo4jTemplate API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
