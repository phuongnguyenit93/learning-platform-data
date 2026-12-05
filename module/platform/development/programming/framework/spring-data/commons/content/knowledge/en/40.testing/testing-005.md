# Testing Method Names, Keywords, and Property Paths

## 1. Method Names Are Part of the Query Contract

With derived queries, a name like `findByStatusAndEmailIgnoreCase` encodes several decisions at once: which properties are read, which conditions are applied, how conditions are combined, and how letter case is handled. A typo can prevent the repository from initializing; a name that remains valid yet points to the wrong property can return wrong results while the application appears to run normally.

Within Spring Data Commons, testing should distinguish three levels:

1. **What the parser understands:** which parts and property paths is the method name parsed into?
2. **Can the module create the query:** are the signature, parameter types, mapping, and keywords supported by the Spring Data module in use?
3. **What does the store return:** does the query executed against real data obey the conditions, ordering, and limits?

A test with a mock repository only confirms the service called the desired method. It does not execute Spring Data's parser or query creator, so it does not prove the method name produces the right query.

## 2. Separate the Components to Test

Consider the method:

```java
List<Customer> findTop2ByStatusOrderByCreatedAtDescIdAsc(String status);
```

It can be read in parts:

```text
find        -> lookup query form
Top2        -> limit to at most two results
By          -> start of predicate
Status      -> filter property
OrderBy     -> start of static sorting
CreatedAtDesc, IdAsc -> ordering and tie-breaker criterion
```

Not every word in the name is a property. For example, the descriptive portion in `findCustomerByEmail` lies before `By`; the predicate property is `email`. Conversely, `First` in the subject part can express a limit, whereas `FirstName` in the predicate can be an actual property name.

Java path names are derived from the domain object model, not from SQL column names or renamed fields in a document. If Java has `emailAddress` while mapping stores it under `email_address`, the derived query is still written based on `EmailAddress`.

## 3. Keywords That Require Counter-Example Data

| Group | Example | What to verify |
| --- | --- | --- |
| Equality comparison | `findByStatus` | Filters on the exact property and value |
| Combining conditions | `findByStatusAndEmail` | Both conditions hold together |
| Alternative branches | `findByStatusOrEmail` | Each branch can contribute results |
| Case sensitivity | `findByEmailIgnoreCase` | Values differing in letter case still match as supported by the store |
| Substring match | `findByEmailContaining` | Differs from equals, starts-with, or ends-with |
| Null | `findByEmailIsNull` | Matches actual null data; not equated with empty string |
| Value set | `findByStatusIn` | Matches filter set and parameter type supported by the module |
| Range | `findByCreatedAtBetween` | Matches both bounds and query/store boundary semantics |
| Limit and order | `findTop2ByStatusOrderByCreatedAtDescIdAsc` | Returns at most two items in stable order |
| Count/exists projection | `countByStatus`, `existsByEmail` | Matches return type and query semantics |

This table does not promise that every keyword works on every datastore. The parser may recognize an operator while the module does not support translating it into a suitable query. Characteristics such as collation, regex, null, arrays, or string comparison must be tested per store.

For `In`, separate the empty-collection case from a populated collection. For a null parameter on an ordinary query method, do not assume it means the same thing as the `IsNull` keyword; behavior must be determined for the API and module in use.

## 4. Property Paths: Valid Does Not Always Mean Intended

### 4.1. A Direct Property Can Shadow a Nested Path

Suppose the model has both read paths:

```text
Customer.addressZipCode
Customer.address.zipCode
```

With the name `findByAddressZipCode`, the parser first tries a direct property matching the full name. When `addressZipCode` exists, that name can resolve to the direct property even though the author meant to access `address.zipCode`.

Use an underscore to mark the split point explicitly:

```java
List<Customer> findByAddress_ZipCode(String zipCode);
```

Both methods can be valid yet carry different meanings:

| Method name | Expected path in this model |
| --- | --- |
| `findByAddressZipCode` | `addressZipCode` |
| `findByAddress_ZipCode` | `address.zipCode` |

Do not add underscores merely for visual formatting. In Spring Data property expressions, underscores act as path delimiters, so naming fields according to standard Java conventions reduces ambiguity. Models with fields containing underscores or special casing need separate inspection and testing against the active parser rules.

### 4.2. CamelCase Splitting Can Also Follow an Unintended Branch

If no direct property matches the full name, the parser tries split points to locate nested properties. A property such as `addressZip` can cause `AddressZipCode` to be interpreted as `addressZip.code` rather than `address.zipCode`, or cause resolution to fail if the chosen branch lacks the subsequent property.

When encountering this, rename intentionally or use `Address_ZipCode` to make the path explicit. Tests should check `toDotPath()` or query results with counter-example data; simply verifying that the application starts up is not enough.

### 4.3. Adding a New Field Can Also Change How an Old Name Is Resolved

A method that previously traversed a nested path can silently switch to a direct property after the domain model gains a field matching the concatenated name. This is a notable regression: there is no typo, the method still runs, yet the condition has changed meaning.

Therefore, when refactoring or extending domain objects, review methods relying on potentially ambiguous property traversal and maintain behavior tests for important queries.

## 5. Testing the Parser with `PartTree`

### 5.1. Minimal Model for Name-Parsing Tests

Parser tests do not need to spin up a Spring context or datastore. The following model suffices to demonstrate property paths and types:

```java
class Customer {
    Long id;
    String email;
    String status;
    Address address;
    String addressZipCode;
    Instant createdAt;
}

class Address {
    String city;
    String zipCode;
}
```

These classes serve parser testing and are not yet entities with storage mapping. The parser seeing a Java path does not mean the module will allow querying every such field, especially when mapping marks a field as transient or does not support the corresponding traversal.

### 5.2. Verify Properties, Condition Types, and Case Handling

Example using JUnit Jupiter and the Spring Data Commons parser API:

```java
import org.junit.jupiter.api.Test;
import org.springframework.data.repository.query.parser.Part;
import org.springframework.data.repository.query.parser.PartTree;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CustomerMethodParsingTest {

    @Test
    void parsesStatusAndEmailIgnoringCase() {
        PartTree tree = new PartTree(
            "findByStatusAndEmailIgnoreCase",
            Customer.class
        );

        var parts = tree.getParts().toList();

        assertEquals(2, parts.size());
        assertEquals("status", parts.get(0).getProperty().toDotPath());
        assertEquals(Part.Type.SIMPLE_PROPERTY, parts.get(0).getType());
        assertEquals("email", parts.get(1).getProperty().toDotPath());
        assertEquals(
            Part.IgnoreCaseType.ALWAYS,
            parts.get(1).shouldIgnoreCase()
        );
    }
}
```

This test proves the parser selects the right two properties and recognizes `IgnoreCase` on the email part. It does not prove the database has the desired collation or that the module's query creator supports that condition for the concrete data type.

### 5.3. Lock Down the Meaning of Ambiguous Paths

The following tests can sit in the same test class; common imports are omitted:

```java
@Test
void distinguishesDirectAndNestedZipCode() {
    PartTree direct = new PartTree(
        "findByAddressZipCode", Customer.class
    );
    PartTree nested = new PartTree(
        "findByAddress_ZipCode", Customer.class
    );

    assertEquals(
        "addressZipCode",
        direct.getParts().toList().get(0).getProperty().toDotPath()
    );
    assertEquals(
        "address.zipCode",
        nested.getParts().toList().get(0).getProperty().toDotPath()
    );
}
```

This is an assertion of path intent, useful when the model has both a direct field and a nested field. Do not assert only the part count, because both interpretations can produce exactly one part.

### 5.4. Verify `And` and `Or` Grouping

The following name expresses two `OR` branches:

```text
findByStatusAndEmailOrAddress_City

(status = ? AND email = ?) OR address.city = ?
```

The parser splits on `OR`, and then each branch contains `AND` parts. It must not be read as `status = ? AND (email = ? OR address.city = ?)`.

```java
@Test
void preservesOrGroups() {
    PartTree tree = new PartTree(
        "findByStatusAndEmailOrAddress_City",
        Customer.class
    );

    List<List<String>> groups = new ArrayList<>();

    for (PartTree.OrPart orPart : tree) {
        List<String> properties = new ArrayList<>();
        for (Part part : orPart) {
            properties.add(part.getProperty().toDotPath());
        }
        groups.add(properties);
    }

    assertEquals(
        List.of(
            List.of("status", "email"),
            List.of("address.city")
        ),
        groups
    );
}
```

If business logic requires a different grouping of conditions, do not invent arbitrary parentheses in the method name. Either rewrite an equivalent expression when it stays readable, or use an explicit query mechanism supported by the module.

### 5.5. Verify Limits, Sorting, and Typos

```java
@Test
void parsesLimitAndStableSort() {
    PartTree tree = new PartTree(
        "findTop2ByStatusOrderByCreatedAtDescIdAsc",
        Customer.class
    );

    assertTrue(tree.isLimiting());
    assertEquals(Integer.valueOf(2), tree.getMaxResults());
    assertEquals(
        Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.asc("id")
        ),
        tree.getSort()
    );
}
```

```java
@Test
void rejectsUnknownProperty() {
    assertThrows(
        PropertyReferenceException.class,
        () -> new PartTree("findByEamil", Customer.class)
    );
}
```

The examples additionally use `org.springframework.data.domain.Sort`, `org.springframework.data.mapping.PropertyReferenceException`, and the corresponding JUnit assertions. A typo writing `Eamil` instead of `Email` should be caught without starting a datastore.

There is no need to pin the entire exception message text, because it may include hints or details that change across versions. Checking the exception type and key meaning is usually more resilient than verbatim message comparison.

## 6. Testing Repository Initialization and Method Signatures

`PartTree` accepts a name string and a domain class. It does not by itself verify the full real repository contract, such as Java method parameter counts, return types, query lookup strategy, or the module's query creator.

With a real repository, verify:

- The right module is selected and the repository binds to the right domain mapping.
- Parameter types and counts match the operator, such as two values for `Between`, no predicate value for `IsNull`, and a parameter form accepted by the module for `In`.
- Special parameters such as `Pageable` or `Sort` are not mistaken for predicate values.
- The keyword is supported by the store on that property type.
- No named query or `@Query` causes the method to take a query path other than derived query creation.

A test context can detect many query-creation errors. However, when an error surfaces depends on bootstrap mode and repository initialization. Under lazy mode or module deferral mechanisms, simply building the context may not create every query; invoke the relevant method to confirm the execution path.

If you are testing an intentionally broken repository to demonstrate startup failure, separate it from normal scanning scope. Do not leave a broken repository alongside other tests where it unintentionally breaks the entire context.

## 7. Testing Behavior with Data That Distinguishes Interpretations

### 7.1. Counter-Example Dataset

A good fixture gives a wrong query an opportunity to return data so the test can tell wrong from right. Suppose we have the following customers; all timestamps are in UTC:

| Label | Email | Status | `address.city` | `address.zipCode` | `addressZipCode` | `createdAt` |
| --- | --- | --- | --- | --- | --- | --- |
| A | `LAN@EXAMPLE.TEST` | ACTIVE | HCM | 70000 | 10000 | 2026-01-01 |
| B | `lan2@example.test` | BLOCKED | HN | 10000 | 70000 | 2026-01-02 |
| C | `minh@example.test` | ACTIVE | HN | 70000 | 99999 | 2026-01-03 |
| D | `other@example.test` | BLOCKED | HCM | 30000 | 30000 | 2026-01-04 |
| E | null | ACTIVE | null | null | 70000 | 2026-01-05 |

Record E has no address. Do not assume nested queries always handle a null address identically across every module; that is a case to verify against actual mapping and queries.

With this dataset:

- Querying nested zip `70000` must distinguish A and C from B and E, which have direct zip `70000`.
- Case-insensitive equality for `lan@example.test` has a longer decoy string `lan2@example.test`.
- Case-insensitive substring query for `lan` can distinguish itself from equality.
- A query with `OR` must retain D even though D is not ACTIVE.
- A `Top2` query ordered by descending time for ACTIVE yields E then C.

### 7.2. Sample Repository

For a module supporting the corresponding operations, the repository can declare:

```java
interface CustomerRepository extends CrudRepository<Customer, Long> {

    List<Customer> findByAddress_ZipCode(String zipCode);

    List<Customer> findByAddressZipCode(String zipCode);

    List<Customer> findByEmailIgnoreCase(String email);

    List<Customer> findByEmailContainingIgnoreCase(String text);

    List<Customer> findByStatusAndEmailOrAddress_City(
        String status, String email, String city
    );

    List<Customer> findTop2ByStatusOrderByCreatedAtDescIdAsc(String status);
}
```

This interface expresses the contract to test; the integration test's domain class must be mapped according to the datastore. For JPA you can use `@Embedded` for `Address`; for a document store, nested structure and mapping must follow that module. The bare model from the parser test above is not sufficient on its own to run integration tests.

### 7.3. Example Assertions for Paths and Condition Groups

Assuming fixtures A–E have been saved and `repository` is a real bean, you can use JUnit with AssertJ:

```java
@Test
void readsNestedZipCodeInsteadOfDirectZipCode() {
    var result = repository.findByAddress_ZipCode("70000");

    assertThat(result)
        .extracting(Customer::getEmail)
        .containsExactlyInAnyOrder(
            "LAN@EXAMPLE.TEST",
            "minh@example.test"
        );
}
```

```java
@Test
void appliesAndInsideEachOrBranch() {
    var result = repository.findByStatusAndEmailOrAddress_City(
        "ACTIVE", "minh@example.test", "HCM"
    );

    assertThat(result)
        .extracting(Customer::getEmail)
        .containsExactlyInAnyOrder(
            "LAN@EXAMPLE.TEST",
            "minh@example.test",
            "other@example.test"
        );
}
```

Record D is an important counter-example. If the fixture only contained ACTIVE customers, both the right grouping and the wrong grouping could pass the test.

The examples assume `Customer` provides the corresponding getters in the real runtime model. They illustrate the assertion portion and must be placed inside the chosen module's test harness, not treated as a standalone runnable suite from isolated snippets.

### 7.4. Testing `IgnoreCase`, Limits, and Ordering

```java
@Test
void matchesEmailWithoutRequiringExactLetterCase() {
    var result = repository.findByEmailIgnoreCase("lan@example.test");

    assertThat(result)
        .extracting(Customer::getEmail)
        .containsExactly("LAN@EXAMPLE.TEST");
}
```

```java
@Test
void returnsNewestTwoActiveCustomersInOrder() {
    var result = repository
        .findTop2ByStatusOrderByCreatedAtDescIdAsc("ACTIVE");

    assertThat(result)
        .extracting(Customer::getEmail)
        .containsExactly(null, "minh@example.test");
}
```

For ordered assertions, use `containsExactly` rather than an order-insensitive assertion. For queries with no guaranteed order, verify the result set in an order-independent way.

To test the `IdAsc` tie-breaker when timestamps are equal, add at least two records sharing the same `createdAt` and verify their IDs. Fixtures A–E only exercise the descending timestamp and limit parts, not enough to prove the tie-breaker criterion works.

A store with a case-insensitive default collation can cause even a query without `IgnoreCase` to match. When the goal is to prove the keyword itself changes query generation, combine parser tests or query observation with an appropriate configuration; do not force a case-sensitive expectation contrary to the chosen collation.

## 8. Pitfalls with Dedicated Methods Like `findById`

Built-in methods such as `findById`, `existsById`, or `deleteById` follow a contract targeting the entity's repository identifier. Do not assume they always behave like an ordinary derived query based on a field named `id`.

In a JPA-specific example, suppose an entity has:

```java
@jakarta.persistence.Id
private Long pk;

private Long id;
```

Repository:

```java
interface CustomerRepository extends CrudRepository<Customer, Long> {
    Optional<Customer> findCustomerById(Long id);
}
```

Here, `findById()` inherited from `CrudRepository` targets the `pk` identifier. The `findCustomerById()` method is declared to generate a derived query against the Java property `id`.

Fixture distinguishing the two behaviors:

| Entity | `pk` | `id` |
| --- | --- | --- |
| X | 1 | 9 |
| Y | 9 | 1 |

When called with value 1, tests should confirm `findById(1L)` returns X while `findCustomerById(1L)` returns Y, according to this mapping and repository contract.

Simply constructing `PartTree("findById", Customer.class)` does not simulate how dedicated repository methods are dispatched. That is another reason integration tests are needed alongside parser tests.

## 9. Choose a Test Environment Matching the Required Guarantees

| Test level | Should prove | Limitations |
| --- | --- | --- |
| Service unit test with mock repository | Service calls the right method and handles results/errors | Does not test parser, mapping, or real queries |
| `PartTree` unit test | Parts, property paths, condition groups, limits, and sort | Does not validate the full query creator or store semantics |
| Repository test with real module | Repository is created and methods run properly on fixtures | Depends on test environment datastore and configuration |
| Test with datastore matching deployment environment | Important differences in collation, nulls, data types, and queries | Requires managing data lifecycle and resources |

With Spring Boot and JPA, a test slice such as `@DataJpaTest` can provide an appropriate context for repository testing. Test annotations and configuration must match the application version in use. Other modules have their own test support; do not use a JPA test slice to draw conclusions about MongoDB or R2DBC.

If using an in-memory replacement database, understand its differences from the deployment database. Passing a query test does not mean collation, empty-string handling, operators, or syntax of the real store have been verified. Use a real test instance or appropriate container when those differences need confirmation.

### Avoid Tests That Only Read Back In-Memory Objects

In JPA, the persistence context can retain a saved entity. When the goal is to verify mapping and that data was truly written, you can flush and clear at the appropriate setup step before running queries/assertions. This is a JPA-specific technique, not an operation to copy verbatim to every repository.

Test transactions with rollback aid isolation in some configurations, yet do not automatically cover async tasks, independent transactions, or other datastores. With reactive repositories, assertions must subscribe to the publisher and await results/errors using appropriate test support; creating a publisher without consuming it does not prove the query ran.

## 10. Design Refactor-Resilient Tests

A useful test suite does not freeze every internal detail. Prefer:

- Direct assertions on ambiguous paths or important operators.
- Fixtures containing matching records and records differing by only the exact condition being distinguished.
- Assertions on exact result sets, plus order when the query guarantees ordering.
- Behavior-describing test names, such as `readsNestedZipCodeInsteadOfDirectZipCode`.
- Boundary tests for null, empty sets, strings with special characters, or timestamps when they belong to the contract.

Do not just assert that `result` is non-null or count is greater than 0. Those assertions can still pass when a predicate is missing, the wrong path is used, or the limit is wrong.

Nor should you always compare generated SQL verbatim. Aliases and query-generation details can change without changing behavior. If you need to verify performance or query shape, make that a separate goal with appropriate evidence; method-name behavior tests still need to assert expected outcomes.

When a method name becomes overly long, branches heavily, or is hard to build counter-example data for, that can be a sign to use an explicit query or another query API supported by the module. Changing how the query is expressed does not remove the need to test predicates and property paths.

## 11. Workflow for Adding a New Repository Method

1. Write down the desired predicate in plain words or an explicitly grouped expression.
2. Identify the Java properties, mapping, and executing store.
3. Choose an appropriate method name, keywords, and parameter types.
4. Add a parser test if there is an ambiguity worth guarding.
5. Build a fixture capable of distinguishing the right query from likely misinterpretations.
6. Run the method on the real repository in the module's test environment.
7. Assert exact results, ordering, limits, and contract edge cases.

For example, for the requirement “ACTIVE customers with a specified email, or customers in HCM,” a BLOCKED record in HCM is a mandatory counter-example to catch grouping mistakenly as `ACTIVE AND (email OR city)`.

For the requirement “postal code inside the address,” you need data where the nested code differs from the direct code. If both fields are always populated identically by fixtures, tests will never catch the query pointing to the wrong field.

## 12. Practice Exercise

A model has `profile.regionCode` and `profileRegionCode`. The repository declares:

```java
List<Customer> findByStatusAndEmailOrProfileRegionCode(
    String status, String email, String regionCode
);
```

The business requirement is: customers with status ACTIVE who simultaneously have the specified email or belong to the region inside `profile`.

Carry out these analysis steps:

1. Write the condition grouping that the current method name actually expresses.
2. Identify which direct field `ProfileRegionCode` can point to.
3. Propose the right expression, using path separation or another query mechanism when needed.
4. Design at least one BLOCKED record in the region and one record with two different region codes as counter-examples.
5. Determine what to verify with `PartTree` and what requires a real repository/store.

Your answer should prove both the condition grouping and the path selection. Simply making the method name longer or seeing the context start up is not enough to confirm the business requirement.

## 13. Key Takeaways

Testing method names must confirm that the parser picks the right keywords, condition groups, and property paths. Real repository tests add evidence that the module builds the query and the datastore returns right results on data that separates wrong from right.

In Spring Data Commons, name structure is parsed under a shared abstraction, while operator capabilities, mapping, and query semantics depend on each datastore. A good test suite maintains that clear boundary and protects intentions that can easily shift when refactoring the domain model.
