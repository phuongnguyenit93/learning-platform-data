# Conditional count, exists, and delete Methods

Spring Data Neo4j lets you declare repository methods to count, check existence, or delete entities conditionally directly through method names. Instead of writing Cypher for every operation, you use prefixes like `countBy`, `existsBy`, `deleteBy`, or `removeBy`, followed by conditions based on entity properties.

In the `SPRING_DATA_NEO4J` module, these methods help the data layer answer common business questions: how many nodes satisfy a condition, whether an email is already in use, or which entities should be deleted by status and timestamp. The key is choosing the right return type, understanding condition scope, and controlling the impact of delete operations on the graph.

## 1. Derived query method name structure

Spring Data parses a query method name into two parts:

- **Subject:** the prefix specifying the operation type, such as `count`, `exists`, `delete`, or `remove`.
- **Predicate:** the part starting after `By`, describing properties and filter conditions.

Example:

```java
long countByStatusAndActiveTrue(PersonStatus status);
boolean existsByEmail(String email);
long deleteByStatusAndLastSeenBefore(PersonStatus status, LocalDateTime cutoff);
```

In `countByStatusAndActiveTrue`, the `count` subject requests a count operation; the predicate is `StatusAndActiveTrue`. The `status` parameter binds to the `Status` condition, while `ActiveTrue` is a fixed boolean condition and needs no second parameter.

The predicate must reference exact properties on the domain class. Spring Data validates property names when initializing repositories; if misspelled, the application can fail right at application context creation rather than waiting until the method is invoked.

## 2. Preparing the entity and repository

Use a `Person` entity to illustrate these operations:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

import java.time.LocalDateTime;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String email;
    private PersonStatus status;
    private boolean active;
    private LocalDateTime lastSeen;

    protected Person() {
    }

    public String getId() {
        return id;
    }
}
```

Status enum:

```java
public enum PersonStatus {
    ACTIVE,
    INACTIVE,
    SUSPENDED
}
```

Repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

import java.time.LocalDateTime;
import java.util.List;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    long countByStatus(PersonStatus status);

    long countByStatusAndActiveTrue(PersonStatus status);

    boolean existsByEmail(String email);

    boolean existsByEmailAndActiveTrue(String email);

    long deleteByStatusAndLastSeenBefore(
        PersonStatus status,
        LocalDateTime cutoff
    );

    List<Person> removeByStatus(PersonStatus status);
}
```

`PersonRepository` extends `Neo4jRepository<Person, String>`, since the entity uses `String` as an application-assigned ID stored as the `id` property. The new methods are derived by Spring Data from their names and `Person` metadata; no manual implementation is needed.

## 3. countBy: counting entities matching a condition

`countBy...` generates a count projection and returns a numeric type. Use it when you need the number of entities matching a condition, such as active users or pending records.

```java
long inactivePeople = personRepository.countByStatus(PersonStatus.INACTIVE);

long activePeople = personRepository.countByStatusAndActiveTrue(
    PersonStatus.ACTIVE
);
```

These two methods express the following conditions respectively:

```text
countByStatus(INACTIVE)
    -> status = INACTIVE

countByStatusAndActiveTrue(ACTIVE)
    -> status = ACTIVE AND active = true
```

When no entities match, the count result is `0`. The primitive `long` type accommodates large counts and avoids handling `null` as with wrapper types in some API contracts.

### Combining multiple conditions

Predicates can be combined with `And` and `Or`:

```java
long countByStatusAndActiveTrue(PersonStatus status);
long countByStatusOrActiveTrue(PersonStatus status);
```

The second method means `status = ? OR active = true`. When using `Or`, re-read the method name as a logical expression to avoid accidentally counting a broader set than intended.

Common keywords in predicates:

| Keyword in method name | Condition meaning |
|---|---|
| `And`, `Or` | Combines logical conditions |
| `Before`, `After` | Compares timestamps or ordered values |
| `GreaterThan`, `LessThan` | Greater than or less than |
| `GreaterThanEqual`, `LessThanEqual` | Greater than/equal or less than/equal |
| `Between` | Within a range |
| `In`, `NotIn` | In or not in a set of values |
| `IsNull`, `IsNotNull` | Checks whether property is null or non-null |
| `True`, `False` | Checks boolean property |
| `Containing`, `StartingWith`, `EndingWith` | Corresponding string conditions |

Exact supported keywords depend on the store and Spring Data version. When using less common operators, check the keyword list for your exact Spring Data Neo4j version rather than inferring solely from the general parser.

### How does countBy differ from count()?

`count()` is an inherited CRUD method on the repository and counts all entities of the repository type. `countByStatus(...)` counts only entities matching the predicate.

```java
long allPeople = personRepository.count();
long suspendedPeople = personRepository.countByStatus(PersonStatus.SUSPENDED);
```

There is no need to load a list of entities and call `.size()` just to get a count. `countBy` directly expresses the counting intent and lets the database perform the aggregation.

## 4. existsBy: checking whether matching entities exist

`existsBy...` returns a `boolean`, fitting questions that only need to know whether at least one entity satisfies a condition.

```java
boolean emailTaken = personRepository.existsByEmail("an@example.com");

boolean activeAccountExists = personRepository.existsByEmailAndActiveTrue(
    "an@example.com"
);
```

Example check before registering a new email:

```java
public void register(String email) {
    if (personRepository.existsByEmail(email)) {
        throw new EmailAlreadyRegisteredException(email);
    }

    // Create and save a new Person according to business rules.
}
```

If you only need a yes/no answer, use `existsBy` instead of `findBy...` to load entities or `countBy...` followed by comparing with `0`. The boolean return matches the use case's exact goal.

### existsById is a reserved method

`existsById(ID id)` is already defined in the CRUD contract. It checks the property annotated with `@Id`, regardless of what the Java property is actually named.

This matters if an entity has an identifier field named `key` and another property named `id`:

```java
@Node("Person")
public class Person {

    @Id
    private Long key;

    private String id;
}
```

With a repository declared as `Neo4jRepository<Person, Long>`, `existsById(10L)` checks `key` because `key` is the `@Id` field. If you want to query the ordinary `id` property, use a method name with a descriptive token before `By` to avoid colliding with the CRUD method, such as:

```java
boolean existsPersonById(String id);
```

The same rule applies to `deleteById`: it is a CRUD method deleting by entity ID, not an arbitrary query method based on a property named `id`. For an ordinary property, you can use a name like `deletePersonById(String id)`.

## 5. deleteBy and removeBy: deleting entities conditionally

`deleteBy...` and `removeBy...` are the two prefixes for declaring predicate-based delete operations. For example, deleting people with a chosen status whose last activity was before a cutoff timestamp:

```java
long deleted = personRepository.deleteByStatusAndLastSeenBefore(
    PersonStatus.INACTIVE,
    LocalDateTime.now().minusMonths(12)
);
```

The method name expresses the condition:

```text
status = INACTIVE
AND lastSeen < cutoff
```

The numeric return value reports how many entities were deleted by the repository operation. If no entities match, the count is `0`.

`removeBy...` is an alternative prefix for derived delete queries. You can declare the method to return a collection if the use case needs the deleted entities:

```java
List<Person> removeByStatus(PersonStatus status);
```

Spring Data Neo4j documentation illustrates both `long deleteBy...` and `List<T> removeBy...`. Choose the return type according to your goal: use `long` or `void` when you only need the operation result; return a collection only when the application genuinely needs the deleted entity data. Large collections increase the amount of data mapped and held in memory.

### Distinguishing deleteById from deleteByStatus

| Method | Method type | Scope |
|---|---|---|
| `deleteById(id)` | Inherited CRUD method | Deletes an entity by its `@Id` field |
| `deleteByStatus(status)` | Derived delete query | Deletes entities whose `status` property matches the condition |
| `removeByStatus(status)` | Derived delete query | Same predicate target, can return deleted entities |

Do not call `deleteByStatus` when the goal is to delete a single entity by ID. Conversely, do not use `deleteById` to query another property just because that property is named `id`.

## 6. Deleting nodes vs. deleting relationships

A derived delete method is built around the repository's domain entity. For example, `deleteByStatus` affects `Person` entities matching the predicate. If the goal is simply to remove a `KNOWS` edge between two people, that is a different operation: the nodes at both ends must remain.

Cypher example for deleting a relationship:

```cypher
MATCH (p:Person {id: $personId})-[r:KNOWS]->(friend:Person)
WHERE friend.id = $friendId
DELETE r;
```

Cypher example for deleting a node along with relationships directly attached to it:

```cypher
MATCH (p:Person {id: $personId})
DETACH DELETE p;
```

`DELETE r` deletes only the matched relationship. `DETACH DELETE p` deletes node `p` along with its adjacent relationships. When using a repository to delete entities, understand Spring Data Neo4j's graph deletion rules and your domain model; do not assume deleting an entity automatically means deleting all distant nodes reachable from it.

If the business requirement is to conditionally delete relationships, or you need exact control over the matched Cypher pattern, use a custom Cypher query via `@Query` or an appropriate query API. Derived delete does not replace a specifically targeted edge-deletion operation.

## 7. Placing delete operations in a transaction and controlling scope

Conditional deletes can affect many nodes. Place the operation in a service and define transactions along business boundaries:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonMaintenanceService {

    private final PersonRepository people;

    public PersonMaintenanceService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public long removeInactivePeople(LocalDateTime cutoff) {
        return people.deleteByStatusAndLastSeenBefore(
            PersonStatus.INACTIVE,
            cutoff
        );
    }
}
```

In this example, the transaction wraps the delete use case. If a business operation involves multiple data operations that must succeed or roll back together, execute them within the same transaction configured for Spring Data Neo4j.

Before a wide-ranging delete operation, you can use a count method with the same predicate to preview the expected scope:

```java
long candidates = personRepository.countByStatusAndLastSeenBefore(
    PersonStatus.INACTIVE,
    cutoff
);
```

This count is helpful for confirmation screens or admin logs. It reflects only the data state at query time; if concurrent writes occur, the preview count and the actual number of deleted entities in the subsequent call may differ. If requirements demand locking or strict guarantees against concurrent changes, design the transaction and concurrency strategy accordingly.

Practical control steps:

1. Clearly define predicates and parameters before running.
2. Use `countBy...` with the same conditions to estimate scope.
3. Verify tenant, status, or timestamp boundaries when they partition data.
4. Choose the smallest return type that satisfies the use case.
5. Place the operation with related updates inside an appropriate transaction.
6. Log the affected entity count and identifying condition details for auditability.

## 8. When to switch to custom Cypher?

Derived queries suit property conditions that can be expressed clearly in a method name. When logic exceeds parser capabilities or requires controlling specific graph patterns, write Cypher.

Scenarios to consider `@Query`:

- Deleting a relationship between two nodes while keeping both nodes.
- Conditions depending on multiple relationship branches or complex graph patterns.
- Needing `count(DISTINCT ...)`, aggregations, or calculations that cannot be cleanly expressed in a method name.
- Needing exact control over which nodes/relationships are matched and returned.
- Method names becoming long, hard to read, or prone to `And`/`Or` precedence confusion.

Example query checking and counting people with an outgoing `KNOWS` relationship from a person:

```java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (p:Person {id: $personId})-[:KNOWS]->(friend:Person)
    RETURN count(DISTINCT friend)
    """)
    long countKnownPeople(@Param("personId") String personId);
```

Cypher makes the graph pattern and distinct target-node count explicit. When a custom query writes or deletes data, verify the `MATCH` conditions on test data first and place the transaction at the right business boundary.

## 9. Common mistakes

| Symptom | Cause | How to handle |
|---|---|---|
| Repository fails to initialize | Property name in predicate does not exist or is misspelled | Check exact spelling against entity properties and data types |
| `countBy...` returns a higher number than expected | Predicate uses `Or` widening results or relationship traversal creates multiple match paths | Check condition logic; use Cypher with `count(DISTINCT ...)` if counting unique nodes |
| `existsBy...` does not return a boolean | Return type does not match an exists projection | Use `boolean` or `Boolean` |
| `existsById` checks the wrong property | Confusing the reserved CRUD method with a derived query on a property named `id` | Use `existsPersonById` or another name to avoid colliding with the reserved signature |
| `deleteBy...` deletes more data than expected | Predicate misses a condition or misuses `Or` | Run a count with the same predicate and verify every parameter before deleting |
| `deleteBy...` has an incompatible return type | Declared return type violates the derived delete contract | Choose `long`, `void`, or an entity collection per your needs and Spring Data version |
| Wanted to delete an edge, but nodes were affected too | Used entity delete when the requirement was relationship deletion | Write Cypher matching the relationship and run `DELETE r` |
| Deleting many entities consumes excessive resources | Returning a large collection or operating over an overly broad scope | Return only a count when possible; narrow scope and evaluate batching/transactions |
| Count result differs from actual deleted count | Data changed between the two calls | Treat the preview count as point-in-time; design synchronization if stronger guarantees are needed |

## 10. Self-check

1. In `countByStatusAndActiveTrue`, which part is the subject and which part is the predicate?
2. Why is `countBy...` better than loading all entities and calling `.size()`?
3. When you only need to know whether an email already exists, should you use `existsByEmail` or `countByEmail`?
4. Does `existsById` check any property named `id` or the field annotated with `@Id`?
5. What is the difference between `deleteByStatus` and `deleteById`?
6. When should you return `List<Person>` from `removeByStatus` instead of returning only a count?
7. Why does deleting a `KNOWS` relationship require a Cypher pattern targeting the relationship instead of a derived delete on `Person`?
8. Why does a preview count not guarantee the deleted entity count will stay identical under concurrent writes?

`countBy` answers how many entities satisfy a condition; `existsBy` answers yes or no; `deleteBy` and `removeBy` perform predicate-based deletion. Use the right subject, the right return type, and sufficiently narrow conditions. When operations involve relationship structures or complex graph patterns, switch to explicit Cypher to control the exact portion of the graph being affected.

## References

- [Spring Data Neo4j — Core concepts: derived count and delete queries](https://docs.spring.io/spring-data/neo4j/reference/repositories/core-concepts.html)
- [Spring Data Neo4j — Defining Query Methods](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
- [Spring Data Neo4j — Repository query keywords](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-keywords-reference.html)
- [Neo4j Cypher Manual — DELETE](https://neo4j.com/docs/cypher-manual/current/clauses/delete/)
