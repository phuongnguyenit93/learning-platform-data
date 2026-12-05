# Null Values, Nested Properties, and Unsupported Conditions

Spring Data derived queries allow describing query conditions via repository method names. With Spring Data KeyValue, these conditions are translated into query expressions for the query engine to evaluate against data in the entity's keyspace. Cases involving `null` values, nested properties, or operators unsupported by the query engine must be designed and tested carefully.

Three questions must be answered when building a repository query: which property is being accessed, how `null` values are interpreted, and whether the adapter/query engine can execute that condition. A syntactically valid method name does not guarantee that its semantics are supported by every adapter.

## 1. Declaring Basic Repository Queries

Suppose an application stores user and address information:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstname;
    private String lastname;
    private String nickname;
    private Address address;

    // Constructors, getters, and setters omitted.
}

public class Address {

    private String city;
    private String country;

    // Constructors, getters, and setters omitted.
}
```

The repository can declare property-based methods:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByLastname(String lastname);

    List<Person> findByNicknameIsNull();

    List<Person> findByAddress_City(String city);
}
```

Spring Data parses the method name, identifies the property path, and builds the query based on the query creator used by the module. With KeyValue, final execution capability also depends on `QueryEngine` and the adapter.

## 2. Finding Properties with Null Values

To find entities where a property equals `null`, use the `IsNull` or `Null` keyword according to supported derived query syntax:

```java
List<Person> findByNicknameIsNull();
```

This method expresses the condition that `nickname` has a null value. The inverse condition can be written with `IsNotNull`:

```java
List<Person> findByNicknameIsNotNull();
```

These two methods express clearer intent than passing a potentially null parameter:

| Method | Intent |
|---|---|
| `findByNicknameIsNull()` | Explicitly specifies that `nickname` must be null. |
| `findByNicknameIsNotNull()` | Explicitly specifies that `nickname` must be non-null. |
| `findByNickname(value)` | Compares `nickname` with the passed value; if `value` can be null, verify how the query creator interprets it. |

When `null` is an important part of a business rule, prefer `IsNull`/`IsNotNull` methods so intent does not depend on how a particular query creator handles null parameters.

### 2.1. Null Is Not an Empty String

`null`, an empty string `""`, and a whitespace-only string are three distinct states:

```java
person.setNickname(null);  // no value
person.setNickname("");    // zero-length string
person.setNickname("   "); // contains whitespace characters
```

`findByNicknameIsNull()` only expresses the null condition. It does not automatically match empty strings or blank strings. If the business logic needs to treat these states as equivalent, normalize the data in the application layer or declare dedicated conditions supported by the query engine.

### 2.2. Null vs. Non-Existent Properties

In a regular Java entity, a property is declared in the class and can hold a null value. This differs from a dynamic document or map that might not contain that field at all.

When using the Map adapter to store Java objects, a null property is typically the state of that field on the object. When using a backend that serializes to a document, the converter might omit null fields or represent them according to its own rules. Therefore, do not assume that "missing field" and "field with a null value" mean the same thing across all backends.

If the application needs to distinguish three states—not provided, explicitly provided as null, and having a value—model them explicitly in the domain layer, for example with a wrapper/command object or a dedicated status field; do not rely on implicit serialization behavior.

## 3. Null Parameters in Derived Queries

A method such as:

```java
List<Person> findByNickname(String nickname);
```

can be called with a `null` argument. How the query creator translates that parameter into a condition depends on the implementation. In common Spring Data derived queries, a null parameter for an equality comparison may be translated into a null-check condition; however, you must verify this with the actual Spring Data KeyValue version and query engine.

Do not rely on an ambiguous call when the intent can be written explicitly:

```java
List<Person> findByNicknameIsNull();
List<Person> findByNicknameIsNotNull();
```

If a method needs to search by a client-supplied value, clearly define how the API handles cases where the client omits the parameter, sends JSON `null`, or sends an empty string. These three cases may carry different business meanings.

## 4. Querying Nested Properties

A property path can traverse nested objects. For `Person.address.city`, the repository can declare:

```java
List<Person> findByAddressCity(String city);
```

To clearly mark the boundary between `address` and `city`, use an underscore:

```java
List<Person> findByAddress_City(String city);
```

The `_` helps the parser unambiguously recognize the path `address.city`, especially when the entity has similarly named properties. For instance, if `Person` has both a direct property `addressCity` and an `address` object containing a `city` property, relying solely on camel case can produce an unexpected parse. Use `_` to specify traversal explicitly.

The property path must match the entity structure and the property-access convention used by the mapping/query engine. Declare appropriate getters/setters for properties involved in queries and test with real entities.

### 4.1. Conditions on Nested Properties

Nested properties can be combined with other conditions:

```java
List<Person> findByAddress_CityAndAddress_Country(
        String city,
        String country
);
```

Or to query for a nested property having a null value:

```java
List<Person> findByAddress_CityIsNull();
```

These methods are only useful when the query creator can parse the property path and the query engine can access values at every level. Start with a single nested property before combining multiple conditions.

### 4.2. When an Intermediate Object Is Null

A case that requires careful attention is `Person.address == null`. When querying `address.city`, the query engine must traverse the `address` object to read `city`. If the intermediate object is null, accessing the nested property may not evaluate cleanly and could throw an evaluation error instead of automatically treating `city` as null.

Do not assume that:

```java
findByAddress_CityIsNull()
```

will include people who have no `address` object. The semantics depend on the query creator and how expressions are evaluated. Write tests covering at least three cases:

1. `address` is null.
2. `address` is non-null, but `address.city` is null.
3. Both `address` and `address.city` have values.

If business logic needs to match both of the first two cases, consider normalizing the model so an `Address` object is always present, storing a separate status, or writing a query/service logic with explicit null handling. Do not attempt safe navigation inside a derived method name; method name syntax is not an arbitrary SpEL expression.

## 5. Multi-Level Property Paths and Data Types

Nested properties can span multiple levels, such as `order.customer.address.city`. However, each level increases coupling to the object structure and the query engine's traversal capabilities.

Before using deep paths, consider:

- Can intermediate properties be null?
- Do getters return the object expected by the query engine?
- Does the leaf type support the comparison operator being used?
- Might the entity change structure in the future?
- Will the adapter have to scan all entries to evaluate the path?

For enums, date/time types, numbers, or custom domain types, verify conversion and comparison rules. Do not assume all types can be compared with the same operators or literal formats.

## 6. Unsupported Conditions

Derived query method names are parsed according to the keyword set and the query creator's capabilities. Some conditions can be recognized by the parser yet cannot be executed by the current query engine or adapter. For example, the backend may not support joins across keyspaces, subqueries, aggregations, full-text search, or operators specific to another database system.

Common limitations to check:

- **Joins across entities/keyspaces:** the KeyValue abstraction does not inherently provide relational joins like SQL.
- **Aggregation and group-by:** grouped counts, multi-field aggregations, or complex pipelines depend on the backend/query engine.
- **Backend-specific operators:** regex, full-text, geo queries, or database-specific operators are not automatically present in every adapter.
- **Complex collection queries:** checking nested elements, nested collections, or multi-level combinations may not be supported.
- **Projections and fetch strategies:** fetching only a subset of fields or controlling data loading depends on the module and backend.
- **Paging and sorting:** API signatures may exist, while actual execution and cost depend on the adapter; verify real support.

The list above is a checklist of features to verify, not a claim that every query engine lacks them. A specialized adapter may support some of these features via native queries. Conversely, a syntactically valid derived query can still fail when the implementation does not support the corresponding operator.

### 6.1. Recognizing Unsupported Errors

Errors may appear when Spring creates repository queries, when the application context starts, or only when the method is called, depending on how queries are parsed and lazily executed. Read the exception to identify which stage failed:

- The parser did not recognize the method name or property path.
- The query creator could not build a condition for the keyword.
- The query engine could not evaluate the expression.
- The adapter/backend does not support the operation or data type.

Do not handle all query errors by catching `Exception` and returning an empty list. Doing so hides configuration bugs and can make the application report "no results" when the query never actually ran.

## 7. Choosing a Solution When a Condition Is Unsupported

When a derived query does not meet your requirements, consider options in this order:

1. **Simplify the condition:** split a complex query into clear steps if the dataset is small and loading the data is acceptable.
2. **Use a different query method:** express the condition using keywords and property paths supported by the query creator.
3. **Use `KeyValueTemplate`/query engine:** build the query directly if the current query engine supports that expression.
4. **Use a specialized adapter or native query:** leverage backend capabilities when joins, indexes, aggregations, or specialized operators are required.
5. **Adjust the data model:** store a derived attribute or a read model tailored to frequent query patterns.

If filtering must happen in the application layer, limit the amount of data read and monitor memory cost and latency. Do not load the entire keyspace onto the heap just to evaluate a condition that a backend could handle more efficiently.

## 8. Designing Understandable Method Names

Method names should clearly reflect intent and avoid property path ambiguity. Example:

```java
public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByNicknameIsNull();

    List<Person> findByNicknameIsNotNull();

    List<Person> findByAddress_City(String city);

    List<Person> findByAddress_CityAndAddress_Country(
            String city,
            String country
    );
}
```

If a method name becomes too long, it may be a sign that the query is tightly coupled to a deep object graph. In that case, consider a custom method with a clear business name or a simpler read model.

## 9. Testing Nulls and Nested Properties

With the Map adapter, create data covering all states to verify semantics:

| Person | nickname | address | city |
|---|---|---|---|
| P1 | `null` | Address object | `Hanoi` |
| P2 | `""` | Address object | `HCMC` |
| P3 | `"Ally"` | Address object | `null` |
| P4 | `"Bee"` | `null` | not applicable |

Then test:

1. Does `findByNicknameIsNull()` select only P1?
2. Does `findByNicknameIsNotNull()` return P2, P3, and P4 according to expected semantics?
3. Does `findByAddress_City("Hanoi")` select P1?
4. How does `findByAddress_CityIsNull()` handle P3 and P4?
5. If querying the nested property fails on P4, at which stage does the exception occur?
6. Does the query distinguish an empty string from null?

Simple JUnit example for the null case:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class PersonRepositoryTest {

    private PersonRepository people;

    @Test
    void findsPeopleWithNullNickname() {
        people.save(person("p-1", null));
        people.save(person("p-2", "Ally"));

        List<Person> result = people.findByNicknameIsNull();

        assertEquals(1, result.size());
        assertEquals("p-1", result.get(0).getId());
    }
}
```

This is a test skeleton: inject the repository from a context configured with the Map adapter and create an isolated store per test. Add dedicated tests for null nested objects rather than inferring behavior from the nickname test.

## 10. Common Misconceptions

| Misconception | Reality | How to Handle |
|---|---|---|
| `IsNull` is the same as searching for an empty string | Null and empty string are two distinct values | Test and normalize according to domain rules. |
| A null nested property is always treated as null | Accessing a null intermediate object can fail during evaluation | Test null intermediate objects and null leaf properties separately. |
| A valid method name means the adapter supports it | Parser, query creator, and backend each have their own limits | Verify at startup and at execution time. |
| All database operators exist in KeyValue | The adapter/query engine may only support a subset of conditions | Use native APIs or adjust the read model if needed. |
| Catching all exceptions and returning an empty list is proper handling | Query errors get turned into wrong business results | Distinguish parser, evaluation, and backend errors. |
| Nested queries are always efficient | The adapter may scan many entries and evaluate property paths | Measure performance and consider indexes/denormalization. |

## 11. Exercises and Checklist

**Exercise 1 — Null:** create two methods `findByNicknameIsNull` and `findByNicknameIsNotNull`; save entities with null, empty, and non-empty nicknames, then compare the results.

**Exercise 2 — Nested property:** declare `findByAddress_City` and query by city. Test with a null `address` and a null `address.city`.

**Exercise 3 — Ambiguous property path:** add an `addressCity` property to `Person` while keeping `address.city`. Compare `findByAddressCity` with `findByAddress_City` and explain the property boundary chosen by the parser.

**Exercise 4 — Unsupported condition:** try a complex or native-specific condition that the current adapter does not support. Record whether the error occurs at startup or query invocation, and propose an alternative.

**Exercise 5 — Model optimization:** for frequent queries by `address.city`, propose a read model or derived attribute that reduces deep traversal; determine how to keep the derived data consistent when the address changes.

- [ ] I can use `IsNull` and `IsNotNull` to express conditions clearly.
- [ ] I distinguish null, empty string, and missing fields.
- [ ] I can write nested property paths using camel case or `_`.
- [ ] I test cases where intermediate objects are null.
- [ ] I know that the query creator and adapter may not support all keywords.
- [ ] I distinguish parser, query evaluation, and backend errors.
- [ ] I know when native queries or read model changes are needed.
- [ ] I do not mask query errors by returning an empty list.

When designing repository queries, express nulls explicitly, use clearly delimited property paths, and test null intermediate objects. At the same time, treat condition support as a property of the query creator and adapter in use, not something guaranteed solely by a method name. This approach keeps queries understandable, uncovers backend limitations early, and prevents technical errors from turning into incorrect business outcomes.
