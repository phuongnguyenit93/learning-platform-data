# Query Property Path, Operator, and Parameter Type Errors

Spring Data KeyValue queries are typically constructed from repository method names or from a `KeyValueQuery`. When a query fails to run properly, the cause usually falls into one of three groups: a property path that does not match the entity, an operator unsuitable for the data type or query engine, or a parameter type incompatible with the compared property.

To diagnose accurately, distinguish the two processing paths. A repository parses the method name into a property path and predicates, then the query creator builds a `KeyValueQuery`. `KeyValueTemplate` accepts `KeyValueQuery` criteria directly. With the default Map adapter, queries and sorts are typically executed by `SpelQueryEngine`; SpEL requires getters and setters for properties being queried or sorted. Other adapters may use their own `QueryEngine`, so do not assume every syntax or operator is supported identically.

## 1. Identifying Which Path the Query Runs Through

Spring Data KeyValue has two common ways to express query conditions:

| Query Approach | Example | Processing Component |
| --- | --- | --- |
| Derived query from repository | `findByReferenceAndTotalCentsGreaterThanEqual(...)` | The repository parser analyzes `PartTree`, property paths, and parameters; then the query creator builds a `KeyValueQuery`. |
| Direct criteria via template | `new KeyValueQuery<>("totalCents >= 10000")` | `KeyValueTemplate` passes the query to the `QueryEngine` registered by the adapter. The default Map adapter uses the SpEL query engine. |

A mistake in a method name usually surfaces when Spring initializes the repository, because the framework must parse the property path and create the query. An error in a SpEL expression may only appear when the application executes the query and the engine evaluates the expression against entities. Distinguishing when the error occurs helps narrow it down faster.

## 2. Entity Model Used in Examples

The examples use `Purchase` with numeric, temporal, and enum properties, plus a nested path through `Customer` and `Address`:

```java
import java.math.BigDecimal;
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("purchases")
public class Purchase {

    @Id
    private String id;

    private Customer customer;
    private PurchaseStatus status;
    private Integer totalCents;
    private BigDecimal discount;
    private Instant createdAt;
    private String reference;

    protected Purchase() {
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public Customer getCustomer() { return customer; }
    public void setCustomer(Customer customer) { this.customer = customer; }
    public PurchaseStatus getStatus() { return status; }
    public void setStatus(PurchaseStatus status) { this.status = status; }
    public Integer getTotalCents() { return totalCents; }
    public void setTotalCents(Integer totalCents) { this.totalCents = totalCents; }
    public BigDecimal getDiscount() { return discount; }
    public void setDiscount(BigDecimal discount) { this.discount = discount; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
    public String getReference() { return reference; }
    public void setReference(String reference) { this.reference = reference; }
}
```

```java
public class Customer {

    private Address address;

    public Address getAddress() { return address; }
    public void setAddress(Address address) { this.address = address; }
}

public class Address {

    private String postalCode;

    public String getPostalCode() { return postalCode; }
    public void setPostalCode(String postalCode) { this.postalCode = postalCode; }
}

public enum PurchaseStatus {
    NEW,
    PAID,
    CANCELLED
}
```

Getters and setters are written explicitly so property accessors and SpEL can read/write properties. In real code, Lombok or records can be used if the application's mapping/query engine supports that model; when using SpEL query/sort per the KeyValue documentation, verify the accessors required by the engine.

## 3. Property Path Error: Query Name Does Not Exist on Entity

The name after `By` must map to a property on the domain type. For example, suppose a repository declares:

```java
List<Purchase> findByTotalAmountGreaterThan(Integer amount);
```

but the entity only has `totalCents`, not `totalAmount`. Spring Data cannot build a valid property path. Compare method names against Java property names, not against SQL column names, JSON labels, or UI display names.

Correct repository for the sample entity:

```java
import java.time.Instant;
import java.util.Collection;
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface PurchaseRepository extends CrudRepository<Purchase, String> {

    List<Purchase> findByTotalCentsGreaterThanEqual(Integer minimumCents);

    List<Purchase> findByStatusAndCreatedAtAfter(
            PurchaseStatus status,
            Instant createdAfter);

    List<Purchase> findByCreatedAtBetween(Instant start, Instant end);

    List<Purchase> findByCustomer_Address_PostalCode(String postalCode);

    List<Purchase> findByStatusIn(Collection<PurchaseStatus> statuses);
}
```

If a property name is wrong, fix the method name or fix the entity model to match the domain. Do not add fake properties just to make the parser accept the query name.

## 4. Nested Paths and Camel Case Ambiguity

Spring Data can parse nested property paths from camel case names. For example, `findByCustomerAddressPostalCode(...)` can be interpreted as `customer.address.postalCode`. The algorithm tries longer property names first; if the entity has a direct property named `customerAddress`, the parser may pick a different split than intended.

Suppose the entity has both structures:

```java
class Purchase {
    private Customer customer;
    private String customerAddress;
    // getters/setters
}
```

When a compound name could be misinterpreted, use an underscore `_` to mark property boundaries explicitly:

```java
List<Purchase> findByCustomer_Address_PostalCode(String postalCode);
```

The path above expresses `customer.address.postalCode`. The `_` character is a reserved separator in property expressions; use standard camel case field names and avoid placing underscores arbitrarily in property names.

Several rules to remember:

- The parser looks for a direct property before attempting to split into nested path segments.
- `_` can be used to lock traversal boundaries when property names are ambiguous.
- The property at each segment must exist on the type of the preceding segment. `customer.address.postalCode` requires `Purchase.customer`, `Customer.address`, and `Address.postalCode` all to be valid.
- Intermediate property types must be accessible via the mapping/accessor used by the query engine.

## 5. Distinguishing `findById` from a Property Named `id`

`findById(ID)` is a reserved method inherited from `CrudRepository`. It always queries by the property marked `@Id`, even if the identifier property has a name other than `id`.

Example:

```java
class Purchase {

    @Id
    private String purchaseKey;

    private String id;
    // getters/setters
}
```

In this case:

```java
Optional<Purchase> findById(String value);
```

references `purchaseKey`, not the `id` property. If you need to query the regular `id` property, place a descriptive token between the subject and `By` to avoid the reserved signature:

```java
Optional<Purchase> findPurchaseById(String id);
```

The same rule applies to reserved methods such as `existsById` and `deleteById`. When querying by identifier, prefer the built-in repository methods. When querying by another property that happens to be named `id`, use a non-colliding derived query method name.

## 6. Checking Getters and Setters When Using SpEL

The Spring Data KeyValue documentation requires getters and setters to be present for properties queried with SpEL. Sorting with `SpelPropertyComparator` also requires getters/setters for the sorted property.

For example, a class with only private fields:

```java
class Purchase {
    private Integer totalCents;
}
```

may fail to satisfy the accessor requirements of SpEL query/sort. Provide JavaBean accessors:

```java
public Integer getTotalCents() {
    return totalCents;
}

public void setTotalCents(Integer totalCents) {
    this.totalCents = totalCents;
}
```

When querying a nested path, check accessors at every segment. For `customer.address.postalCode`, accessors are needed for `customer`, `address`, and `postalCode`. Getters returning `null` must also be accounted for; traversing a property on a null object can cause the expression to fail at execution time.

## 7. Distinguishing Repository Method Operators from SpEL Operators

The two query approaches use two different syntaxes:

| Intent | Derived Query Method | SpEL in `KeyValueQuery` |
| --- | --- | --- |
| Equals | `findByReference(reference)` | `reference == 'INV-1'` |
| Not equals | `findByReferenceNot(reference)` | `reference != 'INV-1'` |
| Greater than | `findByTotalCentsGreaterThan(value)` | `totalCents > 10000` |
| Greater than or equal | `findByTotalCentsGreaterThanEqual(value)` | `totalCents >= 10000` |
| Less than | `findByTotalCentsLessThan(value)` | `totalCents < 50000` |
| Range | `findByCreatedAtBetween(start, end)` | `createdAt between {T(java.time.Instant).parse('2026-01-01T00:00:00Z'), T(java.time.Instant).parse('2026-02-01T00:00:00Z')}` |
| Combined conditions | `findByReferenceAndTotalCentsGreaterThan(...)` | `reference == 'INV-1' and totalCents > 10000` |
| One of a set of values | `findByReferenceIn(references)` | `reference in {'INV-1', 'INV-2'}` |

Derived queries use keywords in the method name, whereas `KeyValueQuery<String>` uses SpEL expressions. Do not put keywords like `GreaterThan` or `Containing` directly into a SpEL string expecting the parser to interpret them like repository names.

Spring Data Commons' keyword list includes groups such as `And`, `Or`, `Between`, `GreaterThan`, `LessThan`, `In`, `IsNull`, `Containing`, `StartingWith`, `IgnoreCase`, and `OrderBy`. This is a general keyword list; the documentation notes that exact support depends on the store and query creator. Verify the capabilities of the adapter you are using before relying on an advanced keyword.

## 8. Choosing Operators Suitable for the Property Type

The operator must make sense for the data type being compared:

| Property Type | Typically Suitable Operators | What to Check |
| --- | --- | --- |
| `String` | `Equals`, `Containing`, `StartingWith`, `EndingWith`, `Like`, `IgnoreCase` | Case rules, empty strings, wildcard characters, and store capabilities. |
| `Integer`, `Long`, `BigDecimal` | `GreaterThan`, `LessThan`, `Between` | Parameter type in the same numeric domain; avoid comparing money with `double`. |
| `Instant`, `LocalDate`, `LocalDateTime` | `Before`, `After`, `Between` | Use the same temporal type and consistent timezone/precision. |
| `Boolean` | `True`, `False`, `Is` | Distinguish `false` from `null`. |
| `Enum` | `Is`, `In`, `Not` | Pass the exact enum type; do not assume enums can be compared with String names. |
| Single property with collection parameter; or collection property | `In`, `NotIn`; `IsEmpty`, `IsNotEmpty` | For `In`, the parameter's element type must be compatible with the property. `IsEmpty`/`IsNotEmpty` apply to collection properties. |

SpEL supports relational operators `==`, `!=`, `<`, `<=`, `>`, `>=` for `Number` and types implementing `Comparable`. The textual operators `eq`, `ne`, `lt`, `le`, `gt`, `ge` are equivalent forms. SpEL also supports logical `and`, `or`, `not`, `between`, and `matches`. However, an expression runs correctly only when the runtime types of both sides are comparable under SpEL semantics.

For null values, use explicit predicates `IsNull`/`IsNotNull` or `property == null`. Do not use `property > null` to express "has a value"; SpEL's null comparison rules are not equivalent to a business null check.

## 9. Parameter Type Must Match Property Type

Declaring parameter types closely aligned with the property type prevents unintended comparisons. For instance, if the entity has `Integer totalCents`, the repository should accept `Integer` or a verified compatible numeric type:

```java
List<Purchase> findByTotalCentsGreaterThanEqual(Integer minimumCents);
```

Avoid declaring the parameter as `String` merely because the value comes from an HTTP query parameter. Parse and validate at the boundary before calling the repository:

```java
public List<Purchase> findAtLeast(String rawMinimum) {
    int minimum;
    try {
        minimum = Integer.parseInt(rawMinimum);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException("minimum must be an integer", ex);
    }

    return purchases.findByTotalCentsGreaterThanEqual(minimum);
}
```

Type pairs that commonly cause errors or wrong results:

- `Integer` property passed a string like `"10000"`.
- `Instant` property passed a `LocalDate` or an unparsed date string.
- `BigDecimal` property passed a `double`, losing decimal precision.
- `PurchaseStatus` property passed a `String` like `"PAID"`.
- `Collection<PurchaseStatus>` property/parameter passed a raw collection or a collection containing Strings.
- Comparing two objects that do not implement `Comparable` using `<`/`>`.

Spring Expression Language has type conversion mechanisms in some contexts, but you should not rely on implicit coercion instead of declaring the right types. The query creator, evaluation context, and adapter can all affect how values are processed. Using the same explicit domain type is the most predictable approach.

## 10. Counting Parameters for Each Predicate Correctly

Each predicate consumes a specific number of parameters depending on the operator type:

| Predicate | Parameter Count | Example |
| --- | ---: | --- |
| `Status` or `StatusIs` | 1 | `findByStatus(PurchaseStatus status)` |
| `TotalCentsGreaterThan` | 1 | `findByTotalCentsGreaterThan(Integer value)` |
| `CreatedAtBetween` | 2 | `findByCreatedAtBetween(Instant start, Instant end)` |
| `StatusIn` | 1 collection/array | `findByStatusIn(Collection<PurchaseStatus> statuses)` |
| `StatusIsNull` | 0 | `findByStatusIsNull()` |
| `ArchivedTrue` | 0 | `findByArchivedTrue()` |

For `Between`, both parameters must be compatible with the property type and ordered as lower bound then upper bound. For `In`, the parameter is a collection of values with a compatible element type. For `IsNull`, `IsNotNull`, `True`, and `False`, do not pass an extra dummy parameter.

Examples:

```java
List<Purchase> findByCreatedAtBetween(Instant start, Instant end);

List<Purchase> findByStatusIn(Collection<PurchaseStatus> statuses);

List<Purchase> findByReferenceIsNull();

List<Purchase> findByTotalCentsGreaterThanAndStatus(
        Integer minimumCents,
        PurchaseStatus status);
```

If parameter order does not match the predicate order in the method name, the query can receive wrong values even though the application compiles. Name variables after properties and use concrete types so mistakes stand out during code review.

## 11. Distinguishing Temporal Types and Range Boundaries

For timestamps, pick a clear domain type. If the entity uses `Instant createdAt`, the repository should also accept `Instant`:

```java
List<Purchase> findByCreatedAtAfter(Instant createdAfter);

List<Purchase> findByCreatedAtBetween(Instant startInclusive, Instant endInclusive);
```

Do not pass raw ISO strings from HTTP directly into the repository. Parse the string into an `Instant` at the controller/service boundary and handle format errors there.

Beyond type matching, agree on boundary semantics. `Between` is typically inclusive at both ends depending on the generated predicate; verify the semantics of the query creator/backend in use. If business logic requires a half-open interval `[start, end)`, use two explicit conditions:

```java
List<Purchase> findByCreatedAtGreaterThanEqualAndCreatedAtLessThan(
        Instant startInclusive,
        Instant endExclusive);
```

`Instant` stores an absolute point in time. If the domain needs local calendar dates, convert to `Instant` using the chosen `ZoneId` before querying, or store a date type matching the business semantics.

## 12. `IgnoreCase` Only Fits String-Semantic Properties

Intent-valid example:

```java
List<Purchase> findByReferenceContainingIgnoreCase(String fragment);
```

Do not use `IgnoreCase` on enums, numbers, Booleans, or timestamps. For strings, also verify whether case-insensitivity is supported by the query creator/adapter. If results depend on collation or locale, test with real inputs such as `i`, `I`, accented characters, and Unicode strings.

If only exact comparison is needed, use equality and normalize values at write time according to domain rules. Do not blindly convert all strings to lowercase if display formatting must be preserved or specific locale rules apply.

## 13. Using `KeyValueQuery` with Valid SpEL Syntax

When using the template directly, the default Map adapter uses SpEL expressions. Example filtering purchases with a reference and total of at least 10,000 cents:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>(
        "reference != null and totalCents >= 10000")
        .orderBy(Sort.by(Sort.Order.desc("createdAt")));

Iterable<Purchase> result = keyValues.find(query, Purchase.class);
```

String literals in SpEL use single quotes. Properties must match JavaBean names and have accessors. When sorting with SpEL, properties in `Sort` must also be valid and have getters/setters.

Do not concatenate arbitrary user input directly into a SpEL expression. If criteria come from a request, validate values by domain type, whitelist allowed fields/operators, and consider derived queries or a query engine with safe parameter binding. Never allow clients to submit raw SpEL expressions to execute against entities.

## 14. Errors When Using Operators on Wrong Types

Some common incorrect examples:

```java
// totalCents is Integer, but the parameter is String.
List<Purchase> findByTotalCentsGreaterThan(String minimum);

// createdAt is Instant, but the parameter is LocalDate.
List<Purchase> findByCreatedAtAfter(LocalDate date);

// status is PurchaseStatus, but the parameter is String.
List<Purchase> findByStatus(String status);
```

Fix the signatures to align with the model:

```java
List<Purchase> findByTotalCentsGreaterThan(Integer minimum);

List<Purchase> findByCreatedAtAfter(Instant createdAfter);

List<Purchase> findByStatus(PurchaseStatus status);
```

For `GreaterThan`, `LessThan`, `Between`, or sorting, the property should be numeric or comparable under semantics supported by the engine. For `Containing`, `StartingWith`, `Like`, and `IgnoreCase`, the property should be a string. For `In`, the element type in the collection must be compatible with the property.

## 15. Diagnosing by Error Timing and Error Type

| Symptom | Cause Group | Where to Check First |
| --- | --- | --- |
| Application context fails to start; repository bean cannot be created | Property name or method predicate cannot be parsed | `PropertyReferenceException`, `QueryCreationException`, property names, and nested paths. |
| Query runs and throws a SpEL error | Missing getter/setter, null nested object, invalid expression syntax, or inapplicable operator | `SpelEvaluationException`, expression, property accessors, and types on both sides. |
| Query succeeds without error but returns an empty list | Property is valid, but data/type/comparison value mismatches | Actual entity type, parameter values, enum, casing, nulls, and stored data. |
| Sort fails | Wrong sort property name or inaccessible property | `Sort.by(...)`, getters/setters, and nested path. |
| Fails only when passing certain arguments | Incompatible parameter or wrong order | Repository signature, predicate order, and runtime type of argument. |
| `Between` returns missing/extra boundary items | Misunderstood inclusive/exclusive semantics or precision | Temporal/numeric types, both bounds, and business rules. |

`PropertyReferenceException` is the exception Spring Data throws when building a `PropertyPath` fails. During repository creation, this error may be wrapped in a query/repository creation exception. When an error appears only at query execution time, read the root cause to distinguish a SpEL error, a property access error, or a backend error. Do not rely solely on the outermost message.

## 16. Workflow for Inspecting a Failing Query

Follow this sequence to avoid changing multiple components blindly at once:

1. **Identify the query path:** repository derived method or `KeyValueTemplate` with `KeyValueQuery`.
2. **Inspect the entity:** verify Java properties, declared types, getters/setters, `@Id`, and nested objects.
3. **Inspect the property path:** split the method name after `By`, verify each segment, and use `_` if the path is ambiguous.
4. **Inspect the operator:** identify whether it is a repository predicate keyword or a SpEL operator; verify adapter/query creator support.
5. **Match parameters:** count parameters per predicate, check order and compile-time/runtime types.
6. **Check nulls and boundaries:** especially for nested paths, `Between`, timestamps, and `IgnoreCase`.
7. **Write a small test:** one matching entity, one non-matching entity, and boundary values.
8. **Read the root cause:** if the error persists, inspect the root exception and the concrete generated query.

## 17. Testing Property Paths, Operators, and Parameter Types

Write repository tests for each property and operator group. Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class PurchaseRepositoryQueryTest {

    @Autowired
    PurchaseRepository purchases;

    @Autowired
    KeyValueOperations keyValues;

    @Test
    void resolvesNestedPropertyPath() {
        Purchase saved = savePurchase(
                "700000", 25000, PurchaseStatus.PAID,
                Instant.parse("2026-01-15T12:00:00Z"));

        List<Purchase> result =
                purchases.findByCustomer_Address_PostalCode("700000");

        assertThat(result).extracting(Purchase::getId).contains(saved.getId());
    }

    @Test
    void comparesNumericPropertyUsingCompatibleParameterType() {
        Purchase saved = savePurchase(
                "700000", 25000, PurchaseStatus.PAID,
                Instant.parse("2026-01-15T12:00:00Z"));

        List<Purchase> result = purchases.findByTotalCentsGreaterThanEqual(20000);

        assertThat(result).extracting(Purchase::getId).contains(saved.getId());
    }

    @Test
    void appliesTemporalRangeWithInstantArguments() {
        Instant start = Instant.parse("2026-01-01T00:00:00Z");
        Instant end = Instant.parse("2026-02-01T00:00:00Z");

        Purchase saved = savePurchase(
                "700000", 15000, PurchaseStatus.NEW,
                Instant.parse("2026-01-15T12:00:00Z"));

        assertThat(purchases.findByCreatedAtBetween(start, end))
                .extracting(Purchase::getId)
                .contains(saved.getId());
    }

    private Purchase savePurchase(
            String postalCode,
            Integer totalCents,
            PurchaseStatus status,
            Instant createdAt) {

        Address address = new Address();
        address.setPostalCode(postalCode);

        Customer customer = new Customer();
        customer.setAddress(address);

        Purchase purchase = new Purchase();
        purchase.setCustomer(customer);
        purchase.setStatus(status);
        purchase.setTotalCents(totalCents);
        purchase.setCreatedAt(createdAt);
        purchase.setReference("INV-TEST");

        return keyValues.insert(purchase);
    }
}
```

The helper builds a complete object graph and lets `KeyValueOperations.insert` assign an ID to the new entity. Do not leave nested properties null when testing deep paths. Use an isolated store or clean data between tests so results do not depend on execution order.

In addition to happy paths, add tests for invalid property paths (confirming context/repository creation fails), null nested properties, wrong parameter types, `Between` with equal bounds, empty `In` collections, and case-varying strings. For repository initialization errors, test the configuration in a separate context test so it does not break the context of other tests.

## 18. Quick Lookup Table

| Issue | Preferred Fix |
| --- | --- |
| `No property ... found` | Compare method name with Java property; check nested path and `_`. |
| Method queries the wrong `id` | Check `@Id` and reserved method `findById`; insert a descriptive token if querying a different `id` property. |
| SpEL cannot read field | Provide getters/setters for queried/sorted properties. |
| `GreaterThan` on String or non-comparable object | Choose a suitable operator or update the model/data type to fit the domain. |
| `Between` gives wrong results | Use two parameters of the same type and clarify range boundary semantics. |
| Enum query returns empty | Pass an enum of the same type as the property; check mapping and stored enum values. |
| Date query does not match | Parse to the same `Instant`/`LocalDate`/`LocalDateTime` type and align timezones. |
| `IgnoreCase` does not work | Verify the property is a String and the adapter/query creator supports the modifier. |
| SpEL query fails on special input | Do not concatenate arbitrary input into expressions; validate/whitelist or use derived queries. |

## 19. Checklist Before Shipping Queries

- Query property exists on the entity and matches the exact Java name.
- Nested paths are verified segment by segment; `_` is used where ambiguous.
- Reserved `findById` is distinguished from derived queries on a property named `id`.
- SpEL properties have getters/setters and nested objects handle nulls appropriately.
- Operators match the right syntax: derived keyword or SpEL operator.
- Operators are supported by the query creator/adapter.
- Parameter types are compatible with property types and in the right order.
- `Between`, `In`, `IgnoreCase`, and null predicates have clear semantics.
- Properties used for sorting exist and are accessible.
- Tests cover matching, non-matching, null, and boundary values.

Query errors are usually straightforward to fix once three layers are separated: whether the property path resolves properly, whether the operator fits the property and query engine, and whether parameters have the right types and positions. With Spring Data KeyValue, also remember that repository derived queries and SpEL `KeyValueQuery` are two distinct representations. Checking layer by layer and verifying with small tests pinpoints the cause without modifying the entity, query, and adapter all at once.

## References

- [Spring Data KeyValue — Template API and SpEL Querying](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — Defining Query Methods](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/repositories/query-methods-details.html)
- [Spring Data KeyValue — Repository Query Keywords](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/repositories/query-keywords-reference.html)
- [Spring Data KeyValue — `SpelQueryEngine` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SpelQueryEngine.html)
- [Spring Data Commons — `PropertyReferenceException` API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/core/PropertyReferenceException.html)
- [Spring Framework — SpEL Operators](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/operators.html)
