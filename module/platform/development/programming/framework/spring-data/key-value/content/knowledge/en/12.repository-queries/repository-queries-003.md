# Querying with Equality, Negation, And, and Or Conditions

In the **SPRING_DATA_KEY_VALUE** module, a repository provides more than just ID-based CRUD operations. Spring Data can also parse query method names to generate search conditions based on entity properties. With Spring Data KeyValue, you can declare methods such as `findByStatus`, `findByStatusNot`, `findByFirstNameAndLastName`, or `findByFirstNameOrLastName` in a repository.

The method name expresses the properties and combination operators; the passed parameters supply the values to compare against. Spring Data parses the method name when creating the repository and translates the condition into a query for the adapter. The method name syntax must match the entity's property names, while execution capabilities and performance depend on the adapter in use.

## 1. Queries Derived from Method Names

A derived query is a query inferred by Spring Data from a repository method name. Instead of manually building `KeyValueQuery` and `Criteria` inside each service, you declare the conditions directly in the method name.

For example, a `Person` entity has properties `firstName`, `lastName`, `status`, and `active`:

```java
@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstName;
    private String lastName;
    private String status;
    private boolean active;

    protected Person() {
    }

    public Person(String id, String firstName, String lastName,
                  String status, boolean active) {
        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
        this.status = status;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }
}
```

The repository can declare property-based query methods:

```java
public interface PersonRepository
        extends KeyValueRepository<Person, String> {

    Iterable<Person> findByFirstName(String firstName);

    Iterable<Person> findByStatus(String status);

    Iterable<Person> findByStatusNot(String status);

    Iterable<Person> findByFirstNameAndLastName(
            String firstName, String lastName);

    Iterable<Person> findByFirstNameOrLastName(
            String firstName, String lastName);
}
```

These methods are declared alongside the CRUD methods inherited from `KeyValueRepository`. `Person` is the entity type, `String` is the ID type; query parameter types must match the corresponding properties.

## 2. Equality Conditions with `findBy...` Method Names

An equality condition is the simplest form of derived query. The part after `By` specifies the property to compare; the first parameter corresponds to that property.

```java
Iterable<Person> findByFirstName(String firstName);
```

Spring Data interprets this method as finding `Person` entities whose `firstName` equals the passed `firstName` value.

Repository call example:

```java
Iterable<Person> people = personRepository.findByFirstName("Lan");
```

Similarly, you can search by status:

```java
Iterable<Person> findByStatus(String status);

Iterable<Person> activePeople = personRepository.findByStatus("ACTIVE");
```

The property name in the method name must match the entity property. If the entity has `firstName`, use `findByFirstName`; do not arbitrarily use a column or display name like `findByFirst_name`.

## 3. Negation Conditions with `Not`

Append the `Not` keyword after the property name to create a condition where the value differs from the passed argument:

```java
Iterable<Person> findByStatusNot(String status);
```

Calling the method:

```java
Iterable<Person> notActive =
        personRepository.findByStatusNot("ACTIVE");
```

Semantically, the query requires `status` to be different from `ACTIVE`. The `Not` keyword is an operator in the method name; it is neither an entity property nor a separate Java call.

Do not confuse `Not` with a null check. For example, `findByStatusNot("ACTIVE")` expresses negation of the passed value; how missing fields or null values are handled depends on the query engine and adapter. If business logic requires checking for null, use the appropriate null keyword when supported by the adapter and test the specific behavior.

Avoid passing `null` into a `Not` method to represent every "no value" case. Clarify whether the business logic needs a different value, a null value, or an unassigned property.

## 4. Combining Conditions with `And`

The `And` keyword combines conditions using logical AND. An entity matches only when all component conditions are satisfied.

```java
Iterable<Person> findByFirstNameAndLastName(
        String firstName, String lastName);
```

Call:

```java
Iterable<Person> people =
        personRepository.findByFirstNameAndLastName("Lan", "Nguyen");
```

Logically equivalent condition:

```text
firstName = "Lan" AND lastName = "Nguyen"
```

Parameter order follows the order properties appear in the method name: `firstName` takes the first parameter, `lastName` takes the second parameter.

Additional conditions can be chained:

```java
Iterable<Person> findByFirstNameAndLastNameAndActive(
        String firstName, String lastName, boolean active);
```

In this case, all three conditions must hold. Long method names can become hard to read; if there are many complex conditions, consider a query object or an appropriate query API rather than creating an overly long method name.

## 5. Combining Conditions with `Or`

The `Or` keyword combines two condition branches using logical OR. An entity only needs to match at least one branch to be selected.

```java
Iterable<Person> findByFirstNameOrLastName(
        String firstName, String lastName);
```

Call:

```java
Iterable<Person> people =
        personRepository.findByFirstNameOrLastName("Lan", "Nguyen");
```

Equivalent condition:

```text
firstName = "Lan" OR lastName = "Nguyen"
```

Because it is OR, results may include people matching only the first name, people matching only the last name, or people matching both. Do not process the results as if every record must satisfy all conditions simultaneously.

## 6. Combining And and Or in the Same Method

Spring Data parses the predicate into OR groups; within each group, parts joined by AND are combined together. Thus, AND binds within each branch before branches are joined by OR.

Example:

```java
Iterable<Person> findByFirstNameAndActiveOrLastNameAndActive(
        String firstName, boolean firstActive,
        String lastName, boolean lastActive);
```

The condition takes the form:

```text
(firstName = ? AND active = ?)
OR
(lastName = ? AND active = ?)
```

Parameter order is determined from left to right according to the properties in the method name. When calling:

```java
Iterable<Person> people =
        personRepository.findByFirstNameAndActiveOrLastNameAndActive(
                "Lan", true, "Nguyen", true);
```

The query returns people whose first name is `Lan` and who are active, or people whose last name is `Nguyen` and who are active.

Because method names do not allow arbitrary parentheses like Java expressions, name methods so that condition groups are easy to read and verify the logic after parsing. If an expression has many branches, nested groups, or requires special precedence, use `KeyValueQuery`/`Criteria` or a clearer query abstraction.

## 7. Syntax Summary Table

| Method name | Logical meaning | Parameters |
|---|---|---|
| `findByStatus(status)` | `status = ?` | One status value |
| `findByStatusNot(status)` | `status != ?` | One status value |
| `findByFirstNameAndLastName(first, last)` | `firstName = ? AND lastName = ?` | First name, last name |
| `findByFirstNameOrLastName(first, last)` | `firstName = ? OR lastName = ?` | First name, last name |
| `findByFirstNameAndActiveOrLastNameAndActive(...)` | `(firstName = ? AND active = ?) OR (lastName = ? AND active = ?)` | Four values in order |

The examples use `findBy` and the requested operators. Spring Data provides many other query keywords, but you should only use keywords supported by the module and the adapter's query engine.

## 8. Parameter Data Types Must Match Properties

Query method parameters should have types compatible with the entity properties. Suppose the entity adds the following properties:

```java
private Integer age;
private Boolean verified;
private Instant createdAt;
```

Corresponding methods can be declared as:

```java
Iterable<Person> findByAge(Integer age);

Iterable<Person> findByVerified(Boolean verified);

Iterable<Person> findByCreatedAt(Instant createdAt);
```

If parameters come from an HTTP request, convert and validate them before calling the repository. Do not pass the string `"18"` to a query for an `Integer age` property and expect every adapter to convert it identically.

For enums, UUIDs, dates/times, or custom types, keep the representation consistent across the entity, parameters, and adapter. If a converter is needed, configure and test the converter together with the query method.

## 9. Declaring the Repository and Enabling Map Repository Scanning

A concrete repository for Spring Data KeyValue should extend `KeyValueRepository`:

```java
public interface PersonRepository
        extends KeyValueRepository<Person, String> {

    Iterable<Person> findByStatus(String status);

    Iterable<Person> findByStatusNot(String status);

    Iterable<Person> findByFirstNameAndLastName(
            String firstName, String lastName);

    Iterable<Person> findByFirstNameOrLastName(
            String firstName, String lastName);
}
```

With the Map adapter, enable repository scanning and point to `KeyValueTemplate`:

```java
@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.people.repository",
    keyValueTemplateRef = "keyValueTemplate"
)
public class PeopleRepositoryConfiguration {
}
```

Ensure the repository package is inside `basePackages`, the template name in `keyValueTemplateRef` exists, and the entity has valid ID/keyspace metadata. Query derivation syntax and capabilities must match the Spring Data Map/KeyValue version used by the project.

## 10. Calling Queries from a Service

A service can invoke query methods just like ordinary Java methods:

```java
@Service
public class PeopleSearchService {

    private final PersonRepository personRepository;

    public PeopleSearchService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    public Iterable<Person> findActivePeople() {
        return personRepository.findByStatus("ACTIVE");
    }

    public Iterable<Person> findPeopleByName(
            String firstName, String lastName) {
        return personRepository.findByFirstNameAndLastName(
                firstName, lastName);
    }
}
```

The repository hides query parsing and adapter access. The service still needs to validate inputs, enforce access permissions, and decide how to consume the results.

## 11. Limitations and Considerations When Using the Map Adapter

Derived queries keep repository code concise, but they do not automatically create indexes for properties. With the Map adapter, property-based queries may need to iterate through entities in the keyspace and evaluate conditions. Consequently, cost can grow with the number of records.

Key points to note:

- ID lookups can use the Map structure directly; property-based queries can be more expensive.
- `And` and `Or` describe condition logic; they do not guarantee that the adapter has indexes for the involved fields.
- Do not assume results are sorted if the method does not request ordering and the adapter does not guarantee it.
- Do not assume `Not` handles null values identically across all adapters.
- `Iterable` does not imply backend paging or streaming.
- Queries in the Map adapter only see data within the adapter/process currently in use.

If the dataset is large or multi-condition queries are called frequently, measure performance and consider a backend with appropriate indexing, filtering, and paging capabilities. If multiple templates use separate adapters, the same repository method can return different result sets depending on which template is injected.

## 12. Testing And, Or, and Not Logic

Tests should verify both matching and non-matching cases, especially when combining multiple operators. For example, given the data:

| ID | First name | Last name | Status | Active |
|---|---|---|---|---|
| `p-1` | Lan | Nguyen | ACTIVE | true |
| `p-2` | Lan | Tran | SUSPENDED | false |
| `p-3` | Minh | Nguyen | ACTIVE | true |
| `p-4` | Hoa | Le | SUSPENDED | true |

Expected logical results:

- `findByStatus("ACTIVE")` matches `p-1` and `p-3`.
- `findByStatusNot("ACTIVE")` matches status values other than `ACTIVE`, which in the sample data are `p-2` and `p-4`.
- `findByFirstNameAndLastName("Lan", "Nguyen")` matches only `p-1`.
- `findByFirstNameOrLastName("Lan", "Nguyen")` matches `p-1`, `p-2`, and `p-3`.
- `findByFirstNameAndActiveOrLastNameAndActive("Lan", true, "Nguyen", true)` matches `p-1` and `p-3`.

When writing tests, collect `Iterable` into a small collection to compare ID sets without depending on result order:

```java
Set<String> ids = new HashSet<>();
personRepository.findByFirstNameOrLastName("Lan", "Nguyen")
        .forEach(person -> ids.add(person.getId()));

assertEquals(Set.of("p-1", "p-2", "p-3"), ids);
```

In addition, verify that the repository initializes properly and query methods are parsed successfully when the Spring context starts. If a method name contains a wrong property or mismatched parameter type, errors may appear at repository creation time or at execution time depending on the infrastructure.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Repository fails to start | Property name in the method does not exist | Cross-check the method name against the entity |
| Query returns no results | Parameter value or type does not match data | Check sample data, Java types, and converters |
| Using `Not` yields unexpected null results | Null semantics differ from assumption | Write dedicated tests for null and use an appropriate null keyword if supported |
| `And`/`Or` returns results that are too broad or too narrow | Misunderstood condition grouping | Rewrite the logical expression and test each branch |
| Parameters are swapped | Parameter order does not match property order in method name | Cross-check signature and call site |
| Query slows down as data grows | Adapter must scan many entities or lacks indexes | Measure workload and consider a suitable backend/query |
| Results differ between two services | Services use different templates/adapters | Check repository bean and `keyValueTemplateRef` |

## 14. Workflow for Building Repository Queries

When creating a query method for Spring Data KeyValue, follow this sequence:

1. Identify the entity properties to search by and each property's data type.
2. Choose the comparison operators: equality, negation, AND, or OR combinations.
3. Name the method using the properties and keywords supported by Spring Data.
4. Declare parameters in the exact order they appear in the method name.
5. Choose an appropriate return type, often `Iterable<Entity>` when you only need to iterate over results.
6. Enable the proper repository scanning and bind it to the intended `KeyValueTemplate`.
7. Test every logical branch, boundary value, null case, and data type.
8. Measure performance with realistic keyspace sizes if the query is used frequently.

Equality, `Not`, `And`, and `Or` conditions allow expressing many common queries directly in the repository interface. Keep method names meaningful, align parameter types with entity properties, and test condition grouping logic. For complex expressions or high-performance requirements, choose an appropriate query API or adapter rather than letting method names grow out of control.
