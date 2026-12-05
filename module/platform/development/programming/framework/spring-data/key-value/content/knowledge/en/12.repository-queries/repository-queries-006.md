# Passing Parameters and Choosing Single or Collection Return Types

In Spring Data KeyValue, repository query methods allow describing queries using method names. The parameters passed when invoking the method supply values for the conditions derived from that name. The return type expresses the cardinality that the use case expects to receive: a single entity (typically via `Optional<T>`) or a collection of entities (`List<T>`, `Iterable<T>`).

These two decisions are related but independent. Parameters define the search criteria; the return type defines the shape of the result. Declaring `Optional<Person>` does not automatically enforce a uniqueness constraint on email, and declaring `List<Person>` does not limit the number of results. The application must choose types that match data rules and handle cases where nothing is found or multiple results exist.

## 1. Preparing the Entity and Repository

The example uses a `Person` entity in the `people` keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstName;
    private String lastName;
    private String email;
    private String status;
    private int age;

    protected Person() {
    }

    public Person(
            String id,
            String firstName,
            String lastName,
            String email,
            String status,
            int age) {
        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
        this.email = email;
        this.status = status;
        this.age = age;
    }

    public String getId() { return id; }
    public String getFirstName() { return firstName; }
    public String getLastName() { return lastName; }
    public String getEmail() { return email; }
    public String getStatus() { return status; }
    public int getAge() { return age; }
}
```

Declaring the repository:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PersonRepository extends KeyValueRepository<Person, String> {

    Optional<Person> findByEmail(String email);

    List<Person> findByLastName(String lastName);

    List<Person> findByStatusAndAgeGreaterThan(String status, int age);
}
```

`KeyValueRepository<Person, String>` specifies `Person` as the entity type and `String` as the ID type. The additional methods are derived queries: Spring Data parses the method names, matches them against properties on the entity, and generates the query conditions.

`@KeySpace("people")` defines the logical region targeted by the repository's queries. The `id` property annotated with `@Id` identifies each `Person` within that region. The repository and query engine process data within this entity's scope without scanning every keyspace in the application.

## 2. How Parameters Are Passed into Derived Queries

Consider the method:

```java
List<Person> findByStatusAndAgeGreaterThan(String status, int age);
```

The method name describes two conditions joined by `And`:

1. `Status` maps to the `status` property; the default operator is equality.
2. `AgeGreaterThan` maps to the `age` property with the greater-than operator.

When invoked:

```java
List<Person> adults = personRepository
    .findByStatusAndAgeGreaterThan("ACTIVE", 18);
```

The first parameter (`"ACTIVE"`) is bound to the `status` condition; the second parameter (`18`) is bound to the `age > 18` condition. Parameter order in the method signature must match the order of condition parts in the method name.

The condition can be expressed logically as:

```text
status = "ACTIVE" AND age > 18
```

These are conditions on entity properties, not SQL column names. Spring Data KeyValue uses the KeyValue query creator and query engine to translate the condition into a query suitable for the adapter.

### Java Parameter Names Do Not Determine Value Binding

In derived queries, parameter binding is based on the method name structure and parameter order, not local variable names at the call site. For instance, renaming `age` to `minimumAge` does not change the condition:

```java
int minimumAge = 18;
List<Person> result = personRepository
    .findByStatusAndAgeGreaterThan("ACTIVE", minimumAge);
```

What matters is that the data types and order of passed arguments match the corresponding properties and operators.

## 3. Choosing a Return Type for a Single Entity

When a use case expects at most one result, you can use `Optional<T>`:

```java
Optional<Person> findByEmail(String email);
```

`Optional<Person>` clearly represents both outcomes:

- Present `Optional`: a `Person` was found.
- `Optional.empty()`: no `Person` was found.

How to call it:

```java
Person person = personRepository.findByEmail("an@example.test")
    .orElseThrow(() -> new IllegalArgumentException("User not found"));
```

If a method declares a direct `Person` return type, a missing result is typically represented by `null`. Using `Optional<Person>` forces callers to handle the absence of data more explicitly.

### When Multiple Results Exist for a Single Return Type

A single-entity return type expresses that the query is expected to return at most one entity. It does not automatically create a unique index or uniqueness constraint on the property. If the data contains multiple entities with the same email while the method declares `Optional<Person>`, Spring Data may throw an incorrect result size error rather than arbitrarily picking one entity.

Therefore, use a single return type only when business rules guarantee uniqueness or the query is appropriately constrained. If multiple results are valid, use a collection return type.

## 4. Choosing a Collection Return Type

When a condition can match multiple entities, use `List<T>` or `Iterable<T>`:

```java
List<Person> findByLastName(String lastName);
```

Example:

```java
List<Person> people = personRepository.findByLastName("Nguyen");

for (Person person : people) {
    System.out.println(person.getFirstName());
}
```

If no entities match, the returned collection is empty. Callers can iterate over the result without a `null` check.

Another option is `Iterable<Person>`:

```java
Iterable<Person> findByStatus(String status);
```

`Iterable` fits use cases that only need to iterate over elements. `List` fits when indexed access or collection operations are needed. Converting an `Iterable` to a `List` may materialize all results in memory, so consider dataset size.

Do not assume `List` guarantees a stable order if the query does not declare sorting or the adapter does not support it. If ordering is a business requirement, define supported sorting and test against the actual adapter.

## 5. Comparing Single and Collection Return Types

| Scenario | Common Return Type | Not Found | Multiple Results |
|---|---|---|---|
| Expect at most one entity | `Optional<Person>` | `Optional.empty()` | Error if multiple results violate the single-result contract |
| Expect at most one entity, nullable | `Person` | `null` | Error if multiple results violate the single-result contract |
| May match multiple entities | `List<Person>` | Empty list | Returns matching entities |
| Only need to iterate results | `Iterable<Person>` | Empty iterable | Returns matching entities |

Choose the return type based on the valid cardinality in the business domain, not on how many records happen to be in the Map at the time of writing code.

## 6. Multiple Parameters and Multiple Conditions

A derived query can combine multiple properties. Example:

```java
List<Person> findByStatusAndLastName(String status, String lastName);

List<Person> findByStatusOrLastName(String status, String lastName);
```

With `findByStatusAndLastName`, both conditions must match. With `findByStatusOrLastName`, either condition may match. When calling, pass values in the exact order:

```java
List<Person> activeNguyen = personRepository
    .findByStatusAndLastName("ACTIVE", "Nguyen");

List<Person> activeOrNguyen = personRepository
    .findByStatusOrLastName("ACTIVE", "Nguyen");
```

Property names in the method must match the entity model. If the entity has `lastName`, use `findByLastName`; do not substitute a column name or another display name.

Operators such as `GreaterThan`, `LessThan`, `Like`, `In`, `Between`, or ignore-case keywords should only be used when supported by the query creator and adapter of the version in use. Do not assume that every keyword across the entire Spring Data ecosystem is uniformly supported in every KeyValue adapter.

## 7. Querying by a Single Value vs. a Set of Values

If the query engine supports the `In` operator, you can pass a collection of values for a property:

```java
List<Person> findByStatusIn(Iterable<String> statuses);
```

Example:

```java
List<Person> people = personRepository.findByStatusIn(
    List.of("ACTIVE", "PENDING")
);
```

The intent is to find `Person` entities whose status belongs to the passed set of values. This illustrates how a parameter can be a collection; verify that the `In` operator is supported by your query engine and adapter before adopting it.

If the use case needs one entity for each known ID, you can use the inherited `findAllById(Iterable<ID> ids)` method. This looks up by ID, which differs from a property-based derived query like `findByStatusIn`.

## 8. Handling Missing Results and Checking Uniqueness

Not finding a record is a normal query outcome. How it is handled depends on the use case:

```java
Optional<Person> optional = personRepository.findByEmail(email);

if (optional.isEmpty()) {
    // Return a not-found response or execute the creation flow.
}
```

If email is considered unique, enforce that rule in the business layer and on writes. The derived query `findByEmail` only describes a search condition; it does not stop two `Person` entities from being saved with the same email.

Example check before creation:

```java
public Person register(Person candidate) {
    if (personRepository.findByEmail(candidate.getEmail()).isPresent()) {
        throw new IllegalStateException("Email is already in use");
    }

    return personRepository.save(candidate);
}
```

This is a simple business check. If multiple requests can register concurrently, the check-then-save sequence can suffer from a race condition. A uniqueness enforcement mechanism appropriate to the actual adapter or backend is needed; a read before a write does not provide an atomic uniqueness guarantee.

## 9. Using Query Methods in a Service

A service can expose clearer APIs for use cases and hide repository method naming details:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class PersonSearchService {

    private final PersonRepository repository;

    public PersonSearchService(PersonRepository repository) {
        this.repository = repository;
    }

    public Optional<Person> findByEmail(String email) {
        return repository.findByEmail(email);
    }

    public List<Person> findByLastName(String lastName) {
        return repository.findByLastName(lastName);
    }

    public List<Person> findActiveAdults(int minimumAge) {
        return repository.findByStatusAndAgeGreaterThan("ACTIVE", minimumAge);
    }
}
```

The service can validate parameters before calling the repository, such as rejecting empty emails or bounding valid ages. Input validation ensures query methods receive values consistent with domain rules.

## 10. Limitations of Query Methods in KeyValue

Derived queries make query declarations concise, but they do not give every adapter the same capabilities or performance.

- The query creator parses method names and builds conditions from entity properties.
- The query engine and adapter decide how conditions are evaluated against data.
- The Map adapter may need to iterate through values for conditions that are not direct ID lookups.
- Do not assume indexes, joins, paging, or result ordering unless supported by the adapter.
- Collection return types may require materializing many entities and increase memory usage.

For data stored in a JVM Map, data is typically lost when the process stops or restarts. When datasets are large, multiple instances need to share data, or transactional and durability guarantees are required, evaluate another backend that meets deployment requirements.

## 11. Testing Parameters and Return Types

Tests should cover zero results, exactly one result, and multiple results:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonRepositoryTest {

    @Autowired
    PersonRepository repository;

    @Test
    void returnsOptionalForSingleResultQuery() {
        repository.save(new Person(
            "p-101", "An", "Nguyen", "an@example.test", "ACTIVE", 25
        ));

        Optional<Person> found = repository.findByEmail("an@example.test");

        assertThat(found).isPresent();
        assertThat(repository.findByEmail("missing@example.test")).isEmpty();
    }

    @Test
    void returnsCollectionForMultipleResultsQuery() {
        repository.save(new Person(
            "p-102", "Binh", "Nguyen", "binh@example.test", "ACTIVE", 30
        ));
        repository.save(new Person(
            "p-103", "Chi", "Nguyen", "chi@example.test", "ACTIVE", 22
        ));

        List<Person> found = repository.findByLastName("Nguyen");

        assertThat(found).hasSize(2);
    }

    @Test
    void bindsParametersToMatchingProperties() {
        repository.save(new Person(
            "p-104", "Dung", "Tran", "dung@example.test", "ACTIVE", 21
        ));

        List<Person> found = repository
            .findByStatusAndAgeGreaterThan("ACTIVE", 18);

        assertThat(found).extracting(Person::getId).contains("p-104");
    }
}
```

This illustrative example needs to run in a Spring test context with a configured repository and adapter. If tests share a Map store, clean up data or use distinct IDs/emails to avoid test execution order dependencies. When testing multiple results for a method returning `Optional`, verify the exact error behavior of the Spring Data version in use.

## 12. Common Mistakes

**Passing parameters in the wrong order.** Parameters are bound in the order properties appear in the method name. Read the method name and match each position in the signature.

**Wrong parameter type.** The Java type of a parameter should be compatible with the corresponding property. For example, if `age` is an integer, do not pass a numeric string unless supported conversion is configured.

**Using a single return type when duplicates can exist.** `Optional<Person>` represents a single result; it does not replace a uniqueness constraint. If multiple results are valid, use `List<Person>` or `Iterable<Person>`.

**Using a collection when business rules allow only one result.** `List` hides duplicate data. If a property must be unique, check and enforce that rule at the appropriate layer.

**Assuming `List` is automatically sorted.** A collection type does not define business ordering. Declare supported sorting or sort explicitly in the application layer.

**Assuming every keyword is supported.** Derived query capabilities depend on the query creator and adapter. Test on the real adapter before relying on advanced operators.

**Forgetting keyspace scope.** A repository manages a single entity type. Query parameters do not make the repository search across all keyspaces.

## 13. Repository Query Method Design Checklist

- The method name references exact entity properties.
- Parameter count, order, and types match the conditions in the method name.
- Use `Optional<T>` or a single entity when at most one result is expected.
- Use `List<T>` or `Iterable<T>` when multiple results are possible.
- Define how missing results and duplicate data are handled.
- Do not confuse the return type with a uniqueness constraint or result limit.
- Use only operators supported by the query creator and adapter.
- Do not depend on ordering without an explicit sort rule.
- Test 0, 1, and multiple results against the target adapter.

Passing parameters accurately and choosing the right return type help repository query methods express the use case's contract clearly. In Spring Data KeyValue, conditions are constructed from the method name and entity properties, while the return type states whether the application expects a single result or a collection; the adapter determines how the query executes against the corresponding keyspace.
