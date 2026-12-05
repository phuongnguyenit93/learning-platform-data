# Detecting Unsupported Keywords or Non-Existent Properties

## Lesson objectives

Spring Data Neo4j (SDN) can generate Cypher queries from repository method names. This reduces the amount of Cypher you have to declare manually, but method names must follow Spring Data's parsing rules and reference valid properties in the Java domain model.

When a method name contains an unsupported keyword or points to a non-existent property, Spring Data cannot construct the query. Errors typically appear when the repository is initialized, as a `QueryCreationException` or a property parsing error such as `PropertyReferenceException`. This is a query configuration error, distinct from a valid query that simply finds no matching data.

This lesson shows you how to read derived query names, verify property paths, distinguish Java property names from Neo4j stored property names, read error messages, and decide when to fix the method name versus when to switch to `@Query`.

## 1. How is a derived query parsed?

A derived query typically has a prefix describing the operation, the `By` keyword, and then property-based conditions:

```java
Optional<Customer> findByEmail(String email);
List<Customer> findByStatusAndAgeGreaterThan(
        String status, int age);
```

You can read the structure as follows:

- `find` is the query operation keyword.
- `By` starts the condition clause.
- `Email`, `Status`, `Age` are entity property names.
- `And` combines conditions.
- `GreaterThan` is a comparison operator recognized by Spring Data.

Spring Data parses the method name into predicate parts, resolves property paths from the domain type, and selects the corresponding operators to build a query. Therefore, a valid method name must satisfy both conditions: the property path exists in the persistence model, and the operator keyword is supported by the module version in use.

Example:

```java
@Node("Customer")
public class Customer {

    @Id
    private String id;

    private String email;

    private String status;

    private int age;

    // Constructors, getters, and setters omitted.
}
```

Methods `findByEmail`, `findByStatus`, and `findByAgeGreaterThan` can be parsed based on the declared properties. If a method references `findByPhoneNumber` while the entity has no `phoneNumber` property, Spring Data cannot derive a query from that model.

## 2. Distinguishing query keywords from property names

A common mistake is writing a word that looks like an operator, yet Spring Data does not recognize it as an operator in that position. When the parser fails to recognize a suffix as a keyword, it may treat part of that name as a property path. If no matching property exists, the error is reported as a missing property.

For example, an entity with a `name` property:

```java
public class Customer {

    private String name;

    // ...
}
```

A method using a supported operator might be:

```java
List<Customer> findByNameContaining(String fragment);
```

If you write a suffix unsupported for derived queries in your SDN version, such as:

```java
List<Customer> findByNameFuzzy(String value);
```

the parser may not recognize `Fuzzy` as an operator. It may try to resolve another property path from the portion after `By`, and then fail because the entity has no matching property. The exact error message depends on how the name is parsed and the Spring Data version.

Do not conclude every `PropertyReferenceException` is caused by a misspelled field name. The property name may be right while the keyword is inappropriate, causing the parser to split the method name differently than intended.

Some common operators in derived queries include:

| Intent | Example suffix or structure | Example method |
|---|---|---|
| Equality match | No suffix needed | `findByStatus(String status)` |
| Greater than | `GreaterThan` | `findByAgeGreaterThan(int age)` |
| Less than | `LessThan` | `findByAgeLessThan(int age)` |
| Within range | `Between` | `findByAgeBetween(int min, int max)` |
| Starts with | `StartingWith` | `findByNameStartingWith(String prefix)` |
| Contains substring | `Containing` | `findByNameContaining(String part)` |
| Within set of values | `In` | `findByStatusIn(Collection<String> values)` |
| Combine conditions | `And`, `Or` | `findByStatusAndAgeGreaterThan(...)` |
| Null check | `IsNull`, `IsNotNull` | `findByEmailIsNotNull()` |

The list above illustrates common forms, not a guarantee that every keyword from every Spring Data module is identically supported in SDN. Check the derived query documentation for your project's SDN version before using a specialized operator. When you need functionality outside query derivation, use `@Query` to write explicit Cypher.

## 3. Property paths must exist in the domain model

Derived queries reference properties of Java entities, not Neo4j labels or stored Cypher property names directly. Spring Data must resolve the property path starting from the repository's domain type.

For example, an entity declares:

```java
@Node("Customer")
public class Customer {

    @Id
    private String id;

    private String fullName;

    private String email;

    // ...
}
```

The following methods reference valid properties:

```java
Optional<Customer> findByFullName(String fullName);

Optional<Customer> findByEmail(String email);
```

If you write `findByFullname`, `findByName`, or `findByDisplayName` when those properties do not exist, query derivation will fail. Java is case-sensitive in identifier names; match the exact property names on the entity.

The Neo4j label name does not determine property names in derived queries. For example, `@Node("Customer")` declares the label, while `fullName` is the Java property being queried. Changing the label does not require renaming the method if the Java property stays unchanged.

### Properties renamed when stored in Neo4j

You can use `@Property` to map a Java property to a different name in the graph:

```java
@Node("Customer")
public class Customer {

    @Id
    private String id;

    @Property("full_name")
    private String fullName;

    // ...
}
```

The derived query method still uses the Java property name:

```java
Optional<Customer> findByFullName(String fullName);
```

Do not write `findByFull_name` just because Neo4j stores the property as `full_name`. `@Property("full_name")` controls the storage name; the property name in the domain model remains `fullName`.

## 4. Checking nested properties and relationship paths

A property path can traverse an associated property or domain structure mapped by SDN. When a method name describes multiple levels, verify that each segment of the path exists and can be resolved from the root entity.

For example, a customer has an address:

```java
@Node("Customer")
public class Customer {

    @Id
    private String id;

    @Relationship(type = "HAS_ADDRESS")
    private Address address;

    // ...
}

@Node("Address")
public class Address {
    private String city;
    private String postalCode;

    // ...
}
```

A method can express searching by address city if that data type and mapping are supported by SDN:

```java
List<Customer> findByAddressCity(String city);
```

Nested property names can sometimes be ambiguous if entities have similarly named properties. Use an underscore to mark the property path boundary explicitly:

```java
List<Customer> findByAddress_City(String city);
```

Here the underscore is a path separator in the method name, not a property name in Neo4j. Only use nested property paths when the model and SDN version support that relationship mapping; if the path is complex or spans multiple relationships, custom Cypher is usually easier to read and control.

For relationships, check:

- Whether the `@Relationship` field exists on the root entity.
- Whether the target node type and filtered property are accurate.
- Whether the relationship direction in the domain mapping matches the graph.
- Whether the queried property is mapped and stored in the domain model.

Do not infer a property path name solely from the Neo4j relationship type. For example, a `PLACED` relationship type might map to a Java field named `orders`; field names and relationship types are separate concepts.

## 5. Identifying errors when repositories initialize

Suppose a repository has an invalid method:

```java
public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    Optional<Customer> findByPhoneNumber(String phoneNumber);
}
```

Meanwhile `Customer` has no `phoneNumber` property. Spring Data can detect the error while creating the repository proxy and throw a chain of exceptions. Common exceptions include:

- `QueryCreationException`: Spring Data cannot create a query for the repository method.
- `PropertyReferenceException`: the parser cannot find the referenced property path.
- A bean initialization exception such as `BeanCreationException` wrapping the inner query error.

The outermost exception name may vary depending on when the error is detected and the framework version. Read the deepest `Caused by` section and the method name mentioned in the message.

For example, the message may state that property `phoneNumber` was not found on type `Customer`. That points you to check the entity and method name before checking the Neo4j connection.

A query derivation error typically surfaces during context initialization, before the method is ever invoked in a request. However, exact timing can depend on lazy/eager repository initialization settings and execution paths. Do not assume every error appears strictly at application startup or strictly when a query is called.

## 6. Distinguishing configuration errors from empty results

These two situations are handled completely differently:

| Situation | What happens | How to check |
|---|---|---|
| Non-existent property | Cannot create a query from the method name | Check the entity and property path |
| Unsupported or misplaced keyword | Parser cannot parse the predicate as intended | Check the keyword and derived query syntax |
| Property exists, query is valid, but no matching nodes exist | Repository returns `Optional.empty()` or an empty collection | Check the data and parameter values |
| Query returns multiple results, but method allows only one | Result size error at execution time | Check cardinality, constraints, and return type |
| Custom Cypher syntax error | Neo4j reports an error when executing the query | Check the Cypher statement and database error details |

For example, `findByEmail("nobody@example.com")` is a valid method if the `email` property exists. If no node matches, the result is `Optional.empty()`. That is not a property reference error.

Conversely, `findByPhoneNumber(...)` does not become a valid query merely because the database currently has no customers with phone numbers. If the entity does not declare that property, query derivation has no basis to build the query.

## 7. Step-by-step troubleshooting process

When you encounter a query creation or property reference error, work through it in order:

1. **Identify the repository method.** Find the exact method name in the exception instead of starting by changing database connections.
2. **Split the method name.** Identify the prefix, `By` boundary, predicate properties, operators, and modifiers such as `OrderBy`, `Top`, or `First`.
3. **Check the domain type.** Verify which entity the repository manages and whether the property actually exists on the entity or nested path.
4. **Check Java names.** If `@Property` is present, use the Java property name in the method, not the physical name in Neo4j.
5. **Verify keywords.** Confirm the operator is supported by your project's SDN version and placed right after the property.
6. **Simplify the method to isolate the error.** Test a simple method like `findByEmail`, then add conditions or keywords one at a time.
7. **Switch to `@Query` when needed.** If conditions exceed query derivation capabilities, write explicit Cypher instead of creating long, hard-to-parse method names.

For example, instead of a complex, hard-to-read method name:

```java
List<Customer> findTop20ByStatusInAndAgeGreaterThanOrderByCreatedAtDesc(
        Collection<String> statuses, int age);
```

you can write a custom query when extra graph conditions or specific filter rules are needed:

```java
@Query("MATCH (c:Customer) " +
       "WHERE c.status IN $statuses AND c.age > $age " +
       "RETURN c " +
       "ORDER BY c.createdAt DESC " +
       "LIMIT 20")
List<Customer> findRecentCustomers(
        @Param("statuses") Collection<String> statuses,
        @Param("age") int age);
```

The method name now expresses the business purpose, while Cypher explicitly states how to query. Even with `@Query`, parameters and return types must match the query and entity mapping.

## 8. Using tests to catch errors early

Repositories should be verified in application context startup tests or Neo4j slice tests. Creating the context catches many query derivation errors before deployment.

Example:

```java
@DataNeo4jTest
class CustomerRepositoryTest {

    @Autowired
    private CustomerRepository customerRepository;

    @Test
    void shouldFindCustomerByEmail() {
        // Create a Customer with a specific email.
        // Save via the repository.
        // Call findByEmail(email).
        // Verify the right Customer is returned.
    }
}
```

This test checks both repository creation and derived query execution. If a method contains a non-existent property, the error can occur when the context is built, before the test method even runs.

Add a review checklist for every method:

- The repository's domain type is identified accurately.
- Every property in the method name exists in the persistent entity model.
- Property names follow the Java domain model, even when `@Property` is used.
- Keywords are supported by the project's SDN version.
- Parameter count and parameter types match the predicate.
- Return type matches the expected result cardinality.
- If querying across relationships, property paths and graph directions are verified.
- Tests exist for both matching and non-matching cases.

Do not intentionally add an invalid method to production code just to see what error the app throws. Use a separate test branch or check the context in a small sandbox experiment, then remove the invalid method before merging.

## 9. Common errors

| Error | Cause | How to handle |
|---|---|---|
| `PropertyReferenceException` | Property path does not exist or parser split the method name unexpectedly | Check the domain entity and keywords |
| `QueryCreationException` | Spring Data could not create a query for the method | Read the root cause in `Caused by` |
| Using Neo4j property name in method | Confusing `@Property("full_name")` with Java name `fullName` | Use `findByFullName` |
| Using an unsupported keyword | Assuming every Spring Data operator exists in SDN | Check version documentation or write `@Query` |
| Wrong nested property path | A segment in the property path does not exist or is ambiguous | Check each level and use `_` to separate when needed |
| Confusing relationship type with Java field name | Using the edge type as a property path | Check the `@Relationship` field on the entity |
| Thinking a property reference error means an empty database | Confusing query creation failure with zero results found | Distinguish startup exceptions from empty Optional/collections |
| Using derived queries for complex graph conditions | Method name is hard to read and exceeds query derivation | Switch to explicit Cypher with `@Query` |

## 10. Self-check

1. What are the main parts of a derived query?
2. Why can `findByFullName` be valid even if Neo4j stores the property as `full_name`?
3. What does `PropertyReferenceException` typically indicate?
4. How does `QueryCreationException` differ from a valid query returning `Optional.empty()`?
5. Why can an unrecognized suffix cause the parser to treat it as part of a property name?
6. What is the purpose of the underscore in `findByAddress_City`?
7. When should you stop extending a method name and use `@Query`?
8. Why do repository initialization tests help catch derived query errors early?

Create a `Customer` entity with `fullName`, `email`, and `age`. Write valid methods to find by email, match names containing a substring, and filter by age. Then test a method using a non-existent property and a method using an invalid suffix. Observe the repository initialization exceptions, fix each error, and confirm that a valid query with no matching data returns `Optional.empty()` or an empty collection.

## References

- [Spring Data Commons — Query Methods](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html)
- [Spring Data Neo4j — Repository support](https://docs.spring.io/spring-data/neo4j/reference/repositories.html)
