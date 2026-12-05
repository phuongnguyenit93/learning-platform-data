# Accessing Nested Properties and Handling Invalid Paths

When querying with `KeyValueTemplate`, expressions can read entity properties and traverse into nested objects. With the Map adapter using the default `SpelQueryEngine`, Spring Expression Language (SpEL) allows writing dot-notation paths such as `address.city`. A path works only when each property exists on the corresponding object type and can be accessed by SpEL according to JavaBean accessor rules.

A misspelled path, traversing through a type that does not have the next property, or accessing an intermediate object that is currently `null` can cause expression evaluation to fail. It is important to distinguish between expression syntax errors, property resolution errors, and valid data that happens to hold a `null` value; each case requires a different handling strategy.

## 1. Nested Properties in the Domain Model

Suppose an application manages users. Each `Person` has an `Address`, and `Address` contains a city and a country code. The model can be represented as follows:

```text
Person
├── id
├── firstname
└── address: Address
    ├── city
    └── countryCode
```

Create the `Address` class:

```java
package com.example.keyvalue.person;

public class Address {

    private String city;
    private String countryCode;

    public Address() {
    }

    public Address(String city, String countryCode) {
        this.city = city;
        this.countryCode = countryCode;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public String getCountryCode() {
        return countryCode;
    }

    public void setCountryCode(String countryCode) {
        this.countryCode = countryCode;
    }
}
```

Create the `Person` class:

```java
package com.example.keyvalue.person;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("persons")
public class Person {

    @Id
    private String id;

    private String firstname;
    private Address address;

    protected Person() {
    }

    public Person(String id, String firstname, Address address) {
        this.id = id;
        this.firstname = firstname;
        this.address = address;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getFirstname() {
        return firstname;
    }

    public void setFirstname(String firstname) {
        this.firstname = firstname;
    }

    public Address getAddress() {
        return address;
    }

    public void setAddress(Address address) {
        this.address = address;
    }
}
```

`Person.address` is the intermediate object. `Address.city` is the property accessed at the next level. The full path from the root object `Person` to the city is `address.city`.

When using SpEL in Spring Data KeyValue queries and sorting, appropriate getters and setters are required for the accessed properties. Therefore, both `Person` and `Address` provide JavaBean accessors for the relevant fields.

## 2. Using KeyValueQuery to Query Nested Properties

`KeyValueTemplate` provides `find`, `count`, and `exists` methods that accept a `KeyValueQuery`. With the SpEL query engine, the query string is evaluated against each object in the domain type's keyspace.

Example finding people located in Ha Noi:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class PersonLookup {

    private final KeyValueOperations template;

    public PersonLookup(KeyValueOperations template) {
        this.template = template;
    }

    public Iterable<Person> findPeopleInHanoi() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("address.city == 'Ha Noi'");

        return template.find(query, Person.class);
    }
}
```

In the expression `address.city == 'Ha Noi'`:

- `address` is a property on the root object `Person`.
- `city` is a property on the `Address` object retrieved from `Person.address`.
- The dot represents navigating from the parent object to the child property.
- The string `'Ha Noi'` is a SpEL literal enclosed in single quotes.

You can combine multiple nested properties:

```java
KeyValueQuery<String> query = new KeyValueQuery<>(
        "address.city == 'Ha Noi' and address.countryCode == 'VN'");

Iterable<Person> people = template.find(query, Person.class);
```

The expression above requires both conditions to be true. The path `address.countryCode` starts from the same intermediate object `address` and reads the `countryCode` field.

In addition to `find`, the same query can be used to count or check whether results exist:

```java
long total = template.count(query, Person.class);
boolean hasPeople = template.exists(query, Person.class);
```

`find` returns matching objects; `count` counts matching objects; `exists` returns `true` if there is at least one result. All three operations use the keyspace corresponding to the `Person` type.

## 3. Nested Paths When Sorting

Dot-separated property paths can also be used in `Sort`. With default SpEL sorting, Spring Data KeyValue uses a comparator that reads values along the property path.

Example sorting people in Vietnam by city name:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>(
        "address.countryCode == 'VN'");

query.setSort(Sort.by(Sort.Direction.ASC, "address.city"));

Iterable<Person> people = template.find(query, Person.class);
```

`address.city` is used as the sort path. The filter condition and the sort path are two separate parts: the condition sits in the `KeyValueQuery` expression, while ordering is configured via `setSort`.

The sort path must also be valid. If `address` does not exist on `Person`, or `Address` does not have `city`, the comparator cannot extract values to compare. Test both query paths and sort paths with representative data, especially when nested properties can be `null`.

## 4. Distinguishing Valid Paths, Invalid Paths, and Null Values

The three situations below are often confused:

| Situation | Example | Meaning |
|---|---|---|
| Valid path, non-null value | `address.city` returns `Ha Noi` | Can compare or filter on the value |
| Valid path, null value | `address.city` exists but equals `null` | Model is valid; define how null should be handled |
| Invalid path | `address.town` when `Address` has no `town` | SpEL cannot resolve the property |

A `null` value does not mean the path is wrong. If `Address.city` is a valid field that has not been populated yet, the expression accesses a real property with an empty value. Conversely, if the `Address` class has no `town` property, the path `address.town` is structurally invalid regardless of whether current records have data.

Similarly, if `Person.address` is `null`, the path `address.city` has a valid first property, but the intermediate object has no instance to read `city` from. This is a null-data issue midway along the path, not a property-name typo.

## 5. Handling Null Intermediate Objects

If `address` might not be present, decide clearly what the query should do for people without an address.

### Filtering Specifically for Objects Without an Address

You can inspect the intermediate property directly:

```java
KeyValueQuery<String> query = new KeyValueQuery<>("address == null");

Iterable<Person> peopleWithoutAddress =
        template.find(query, Person.class);
```

This is explicit when business logic needs to find people who have not provided an address.

### Using Safe Navigation When Reading Child Properties

SpEL supports the safe navigation operator `?.`. This operator avoids continuing traversal when the left-hand object is `null`:

```java
KeyValueQuery<String> query = new KeyValueQuery<>(
        "address?.city == 'Ha Noi'");

Iterable<Person> people = template.find(query, Person.class);
```

If `address` is `null`, the expression `address?.city` evaluates to `null`; the comparison with `'Ha Noi'` does not match. Safe navigation is useful when data may lack intermediate objects while the query still needs to run across the whole dataset.

Safe navigation only handles cases where an intermediate object is `null`. It does not fix misspelled property names. If `Address` has no `city`, `address?.city` is still an invalid path whenever `address` holds a real object.

### Do Not Turn Every Error into an Empty Result

Do not catch every exception during querying and return an empty list. Doing so makes typos, mapping errors, or configuration errors look like "no matching records found." Handle nulls within the expression and let invalid-path errors surface during development, testing, or operations.

## 6. Common Forms of Invalid Paths

### Wrong Property Name on the Root Object

```java
new KeyValueQuery<String>("firstName == 'An'");
```

If the entity only declares `firstname`, the expression `firstName` does not match the property name. SpEL property names must match the JavaBean property actually exposed by the class.

### Wrong Property Name at a Nested Level

```java
new KeyValueQuery<String>("address.town == 'Ha Noi'");
```

If `Address` only has `city`, the path `address.town` is invalid. Fix the name to `address.city` or add the `town` property to the model if it genuinely represents business data.

### Traversing Through a Type Without the Next Property

Suppose `Person.address` is `Address` and `Address.city` is `String`. The path `address.city.name` is invalid because `String` does not have the business property `name` intended by the query. When designing paths, check the type of each link in the chain, not just the final segment.

### Missing Required Getters or Setters

If a field exists but the class does not expose the accessors required by SpEL, querying or sorting may fail to read the property. Check getters and setters on both the root object and every nested object. Avoid checking only the outer class because `address.city` needs access to both `Person.address` and `Address.city`.

### Using Storage Names Instead of JavaBean Property Names

SpEL accesses properties via its property-accessor mechanism. If the field is `countryCode`, the path name should be `address.countryCode`; do not change it to a database column name, JSON field name, or UI display label unless the model actually declares that property.

### Incorrect Expression Syntax

```java
new KeyValueQuery<String>("address.city = 'Ha Noi'");
```

In SpEL, the equality comparison operator is `==`. The `=` sign is used for assignment in SpEL contexts and cannot be substituted for comparison. In addition, ensure quotes and parentheses are balanced and logical operators are written properly.

## 7. Recognizing Syntax Errors and Evaluation Errors

SpEL processes expressions in two stages that can produce two categories of errors:

| Error Group | Example | Interpretation |
|---|---|---|
| Parse error | Missing quote or malformed expression structure | SpEL cannot parse the string into an expression |
| Evaluation error | `address.town` when `Address` has no `town` | Expression is syntactically valid, but the property cannot be read on an actual object |
| Null traversal error | `address.city` when `address == null` | Intermediate object does not exist at evaluation time |

Syntax errors typically relate to `SpelParseException`; property-reading errors typically relate to `SpelEvaluationException`. Depending on the adapter and exception translator, errors may be thrown directly or wrapped in another persistence exception. When diagnosing, inspect the root exception (`cause`) rather than relying only on the outermost exception class.

With a query engine that evaluates expressions over objects in the keyspace, a property error may appear only when an actual object is evaluated. Therefore, testing paths against data containing both nested objects and null values is more informative than merely constructing a `KeyValueQuery` and checking the initialized query object.

## 8. Procedure for Inspecting a Property Path

When a query throws an error or returns unexpected results, check in order:

1. **Identify the root type:** which domain type is the query running against, e.g., `Person.class`?
2. **Split each path segment:** for `address.city`, the first segment is `address` and the second is `city`.
3. **Check intermediate types:** does `Person.address` have type `Address` as expected?
4. **Check accessors:** does `Person` have `getAddress()`/`setAddress()` and does `Address` have `getCity()`/`setCity()`?
5. **Check for nulls:** do any records have `address == null`?
6. **Check the expression:** do quotes, comparison operators, and logical operators follow SpEL syntax?
7. **Check sorting separately:** if filtering succeeds but sorting fails, verify every path in `Sort`.
8. **Read the root exception:** distinguish a parse error from a property evaluation error or an adapter error.

For long paths, test from short to long. For example, test `address` first, then `address.city`, and finally add combined conditions. This helps pinpoint the exact failing segment.

## 9. Testing Nested Property Queries

Include integration tests with at least one entity that has an address and one entity without an address. For example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

@SpringBootTest
class PersonNestedQueryTest {

    @Autowired
    private KeyValueOperations template;

    @BeforeEach
    void setUp() {
        template.delete(Person.class);
        template.insert("U-1", new Person(
                "U-1", "An", new Address("Ha Noi", "VN")));
        template.insert("U-2", new Person(
                "U-2", "Binh", new Address("Da Nang", "VN")));
        template.insert("U-3", new Person(
                "U-3", "Chi", null));
    }

    @Test
    void findsPersonByNestedCity() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("address.city == 'Ha Noi'");

        Iterable<Person> result = template.find(query, Person.class);

        assertThat(result)
                .extracting(Person::getId)
                .containsExactly("U-1");
    }

    @Test
    void safeNavigationSkipsPeopleWithoutAddress() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("address?.city == 'Da Nang'");

        Iterable<Person> result = template.find(query, Person.class);

        assertThat(result)
                .extracting(Person::getId)
                .containsExactly("U-2");
    }
}
```

This is an integration test example; `Person` and `Address` need the constructors, accessors, and annotations described earlier. The test context must configure `KeyValueOperations` with an adapter whose query engine supports SpEL. If the implementation returns an `Iterable` not directly handled by AssertJ in your version, convert the result to a `List` before asserting.

Test invalid paths in a separate test so errors are not overlooked:

```java
KeyValueQuery<String> invalidQuery =
        new KeyValueQuery<>("address.town == 'Ha Noi'");

// When the query is evaluated on a Person with an Address,
// the non-existent town path will raise a SpEL error.
template.find(invalidQuery, Person.class);
```

In real tests, you can use `assertThatThrownBy` and verify that the root exception is a SpEL evaluation error. The outermost exception class can depend on the adapter's exception translator, so do not assume every configuration throws the same wrapper.

## 10. Avoid Confusing Template SpEL with Derived Query Methods

Spring Data KeyValue also supports query methods generated from repository method names. That mechanism parses the method name into a property path before building a query. For example:

```java
public interface PersonRepository
        extends KeyValueRepository<Person, String> {

    List<Person> findByAddressCity(String city);
}
```

`findByAddressCity` can be parsed into the path `address.city`. If the model has an `addressCity` property on the root and the method name becomes ambiguous, you can use an underscore to mark the traversal boundary explicitly:

```java
List<Person> findByAddress_City(String city);
```

This is Spring Data repository method-name parsing syntax. It differs from template queries using SpEL expressions, where you write `address.city` directly in `KeyValueQuery`. Do not use underscores inside a SpEL string in place of dots for property navigation.

## 11. Limitations When Accessing Nested Collections

A simple path such as `address.city` works when `address` is a single object. If the property is a collection, such as `List<Address> addresses`, the expression `addresses.city` does not automatically extract `city` from every element.

When you need to filter by elements in a collection, choose a query representation supported by the query engine, or iterate and filter at the application layer. SpEL has collection selection and projection operators, but support inside queries should be verified against your specific Spring Framework version and `QueryEngine`. Do not assume every KeyValue adapter supports the same expressions or offers comparable performance.

If querying collections is a frequent operation over large datasets, consider redesigning the model or selecting an adapter with suitable query capabilities. The Map adapter and default SpEL query engine target in-memory structures and do not automatically maintain indexes for every nested path.

## 12. Performance and Maintainability

With the Map adapter, the default query engine uses SpEL to evaluate conditions over objects in the keyspace. Multi-level access increases the number of property-access steps per inspected object. If the keyspace contains many records, scanning and expression evaluation costs can become significant.

Some guidelines:

- Keep the object graph at a reasonable depth with clear property names.
- Use simple getters/setters and avoid network calls or secondary queries inside accessors.
- Avoid repeating long, error-prone paths across many queries.
- Write tests for critical paths and null cases.
- For frequently used SpEL queries, consider enabling SpEL compilation mode per Spring Framework guidance and measure performance before and after.
- If you need deep queries, collection filtering, or sorting over large datasets, evaluate another adapter/query engine instead of assuming Map is sufficient.

Do not optimize by inventing artificial properties just to make querying easier if those properties have no meaning in the domain model. If a value is queried frequently, you can consider a controlled derived property, but ensure the derived value never drifts from the source data.

## 13. Controlling User-Supplied Paths

Do not take an arbitrary string from a request and concatenate it directly into a SpEL expression or sort path. Valid property names should be selected from an allowlist in the application.

For example, instead of passing a raw `sortField` from an HTTP request into `Sort.by(sortField)`, map the API value to predefined paths:

```java
String propertyPath = switch (requestedSort) {
    case "city" -> "address.city";
    case "firstName" -> "firstname";
    default -> throw new IllegalArgumentException("Unsupported sort field");
};

Sort sort = Sort.by(Sort.Direction.ASC, propertyPath);
```

An allowlist prevents path errors from arbitrary user input and restricts the expression surface evaluated by the application. For filter values, use a safe value-passing mechanism appropriate to the query API in use; avoid concatenating raw input strings into SpEL expressions.

## 14. Checklist Before Using Nested Property Paths

- [ ] The query's root type is correctly identified.
- [ ] Every segment in the path exists on the preceding object's type.
- [ ] Path names match JavaBean properties, not column names or display labels.
- [ ] Required getters/setters are present on both the root object and nested objects.
- [ ] It has been determined whether intermediate objects can be `null`.
- [ ] Safe navigation or null checks are used when required by business logic.
- [ ] The SpEL expression has valid syntax and uses the right operators.
- [ ] Sort paths are tested independently from filter conditions.
- [ ] Tests cover valid nested data, null data, and invalid paths.
- [ ] Property paths or expressions are never concatenated from untrusted input.
- [ ] Query cost has been evaluated at realistic keyspace sizes.

## 15. Self-Check Exercises

1. For `Person.address.city`, what is the type of the root object and what is the type of the intermediate object?
2. Why can `address.city` be valid when `city == null`, whereas `address.town` is an invalid path if `Address` does not declare `town`?
3. What case does safe navigation `address?.city` handle? Can it fix a property-name typo?
4. Why do SpEL queries and derived query methods use two different syntaxes for writing property paths?
5. If filtering works properly but `Sort.by("address.city")` fails, what should you check?
6. Why should you not accept a sort path directly from a request and pass it to the SpEL comparator?
7. When should you move nested collection queries to a different adapter/query engine?

**Hint:** For each path, draw the chain of types from the root down to the final property, then mark where `null` can occur. This helps separate structural path errors from missing-value data.

## References

- [Spring Data KeyValue – Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue – KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data Commons – Defining Query Methods / Property Expressions](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/repositories/query-methods-details.html)
- [Spring Framework – Spring Expression Language](https://docs.spring.io/spring-framework/reference/core/expressions.html)
