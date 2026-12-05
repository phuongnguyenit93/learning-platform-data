# Testing Query Operators, Nulls, and Nested Properties

In the **SPRING_DATA_KEY_VALUE** module, repositories and `KeyValueTemplate` allow querying entities by properties within a keyspace. Method names such as `findByStatus`, `findByAgeGreaterThan`, `findByNicknameIsNull`, or `findByAddress_City` are parsed by Spring Data to build query criteria. When using the Map adapter, testing against the real adapter is essential because method name parsing and how the query engine evaluates properties still must align with mapping and the store's capabilities.

Query tests should verify three groups of behaviors: whether operators select the right records; how null values are handled; and whether property paths access nested properties accurately. Results should be compared by IDs or value sets, without depending on order unless the query declares a `Sort`.

## 1. Why Must Query Methods Be Tested on a Real Adapter?

Spring Data can parse a method name into criteria, but the adapter/query engine decides how those criteria execute against the data. A method can parse successfully yet behave differently from application expectations due to:

- Incorrect property names or mismatches with mapping metadata.
- Parameter types incompatible with field types.
- Operators unsupported by the query engine/adapter.
- Null values interpreted differently from application assumptions.
- Nested property paths unsupported by the adapter or having custom null-parent handling.
- Stale test data remaining in the Map and affecting results.

Mock repositories only verify that a service calls the right method with the right arguments. Mocks do not verify whether Spring Data parses method names, evaluates operators, handles nulls, or reads nested properties properly. Those behaviors require integration tests with real repositories and adapters.

## 2. Sample Entity and Test Data

The example uses a `Customer` entity with simple fields and a nested `Address` object:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String status;
    private Integer age;
    private String nickname;
    private Address address;

    protected Customer() {
    }

    public Customer(String id, String name, String status,
                    Integer age, String nickname, Address address) {
        this.id = id;
        this.name = name;
        this.status = status;
        this.age = age;
        this.nickname = nickname;
        this.address = address;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}

public class Address {

    private String city;
    private String district;

    protected Address() {
    }

    public Address(String city, String district) {
        this.city = city;
        this.district = district;
    }
}
```

In the example, `age` uses `Integer` instead of `int` so it can represent null. `nickname` can also be null. `address` is a nested object; both `address` and `address.city` can be absent.

Fixture data:

| ID | Name | Status | Age | Nickname | Address |
|---|---|---|---:|---|---|
| `c-01` | Lan | ACTIVE | 25 | `lan` | Da Nang / Hai Chau |
| `c-02` | Minh | ACTIVE | 18 | null | Hanoi / Ba Dinh |
| `c-03` | Hoa | SUSPENDED | 35 | empty string | Da Nang / Son Tra |
| `c-04` | Nam | SUSPENDED | 42 | `nam42` | null address |
| `c-05` | An | ACTIVE | null | null | null city / null district |

The fixture includes normal values, boundary values, nulls, and empty strings so tests do not accidentally conflate distinct states.

## 3. Declaring the Repository for the Operators Under Test

The repository extends `KeyValueRepository` and declares the query methods:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Iterable<Customer> findByStatus(String status);

    Iterable<Customer> findByStatusNot(String status);

    Iterable<Customer> findByAgeGreaterThan(Integer age);

    Iterable<Customer> findByAgeBetween(Integer minimum, Integer maximum);

    Iterable<Customer> findByStatusIn(Collection<String> statuses);

    Iterable<Customer> findByNicknameIsNull();

    Iterable<Customer> findByNicknameIsNotNull();

    Iterable<Customer> findByAddress_City(String city);

    Iterable<Customer> findByAddress_CityIsNull();
}
```

`Address` in `findByAddress_City` is a property of `Customer`; `City` is a property of `Address`. The underscore clearly separates property paths, preventing the parser from misinterpreting it as a property named `addressCity` if the entity had one.

The operators in the example are common Spring Data query method forms. Run tests with your project's Spring Data KeyValue version and adapter to confirm concrete execution support; do not infer that every keyword recognized by Spring Data Commons is supported by every query engine.

## 4. Configuring Integration Tests with a Map Repository

Integration tests need to initialize a Spring context with repository scanning and a `KeyValueTemplate` attached to a Map adapter. The configuration example below illustrates the setup; package imports for `MapKeyValueAdapter` and beans must match the Spring Data Map/KeyValue version in your project:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.customer.repository",
        keyValueTemplateRef = "keyValueTemplate"
)
class TestKeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Tests can use `@SpringJUnitConfig(TestKeyValueConfiguration.class)` or an existing Spring Boot configuration to inject `CustomerRepository`. Do not create a mock repository in tests aimed at verifying query semantics.

## 5. Preparing Fixtures and Isolating Tests

Each test must start from a known dataset. For repositories backed by the Map adapter, you can clear the keyspace with `deleteAll()` and then save the fixture:

```java
@SpringJUnitConfig(TestKeyValueConfiguration.class)
class CustomerRepositoryQueryTests {

    @Autowired
    CustomerRepository repository;

    @BeforeEach
    void setUp() {
        repository.deleteAll();

        repository.saveAll(List.of(
                new Customer("c-01", "Lan", "ACTIVE", 25,
                        "lan", new Address("Da Nang", "Hai Chau")),
                new Customer("c-02", "Minh", "ACTIVE", 18,
                        null, new Address("Hanoi", "Ba Dinh")),
                new Customer("c-03", "Hoa", "SUSPENDED", 35,
                        "", new Address("Da Nang", "Son Tra")),
                new Customer("c-04", "Nam", "SUSPENDED", 42,
                        "nam42", null),
                new Customer("c-05", "An", "ACTIVE", null,
                        null, new Address(null, null))
        ));
    }

    private Set<String> ids(Iterable<Customer> customers) {
        Set<String> result = new HashSet<>();
        customers.forEach(customer -> result.add(customer.getId()));
        return result;
    }
}
```

This is a test skeleton: add the necessary imports, constructors/getters, and test context configuration for your project. If multiple test contexts share a singleton Map, ensure data is cleaned or create a separate adapter per context. Never let tests depend on execution order.

## 6. Testing the Equality Operator

`findByStatus` expresses an equality condition on the `status` property:

```java
@Test
void findsCustomersByEqualStatus() {
    assertEquals(
            Set.of("c-01", "c-02", "c-05"),
            ids(repository.findByStatus("ACTIVE"))
    );
}
```

This test verifies:

- The `status` property is resolved properly.
- String values are compared by equality.
- Entities with other statuses do not appear.
- Results do not depend on the Map's iteration order.

Also add tests for unmatched values and empty strings if the domain allows them:

```java
@Test
void returnsEmptyResultWhenNoStatusMatches() {
    assertTrue(ids(repository.findByStatus("UNKNOWN")).isEmpty());
}
```

Do not only check `size()` if two different entities could accidentally swap due to duplicate IDs or shared fixtures. Comparing ID sets catches exactly which records are returned.

## 7. Testing the Negation Operator (Not)

`findByStatusNot` finds entities whose status value differs from the supplied value:

```java
@Test
void findsCustomersWithDifferentStatus() {
    assertEquals(
            Set.of("c-03", "c-04"),
            ids(repository.findByStatusNot("ACTIVE"))
    );
}
```

The fixture above has no null statuses, so the test focuses on negation over non-null values. Null semantics should be tested separately rather than inferred from this `Not` test.

Never assume `Not` always includes or excludes nulls according to business intent. Create a fixture with null fields and write a test verifying the query engine's behavior. If business rules want "not equal to ACTIVE and has a value," combine the null check explicitly if the API supports it.

## 8. Testing Comparison and Range Operators

For numeric fields, you can test operators like `GreaterThan` and `Between`:

```java
@Test
void findsCustomersOlderThanThreshold() {
    assertEquals(
            Set.of("c-03", "c-04"),
            ids(repository.findByAgeGreaterThan(25))
    );
}

@Test
void findsCustomersWithinInclusiveRange() {
    assertEquals(
            Set.of("c-01", "c-03"),
            ids(repository.findByAgeBetween(25, 35))
    );
}
```

For `Between`, verify the lower and upper bounds according to the keyword's semantics in the version in use. Tests should include values equal to, less than, and greater than the bounds. If the field is nullable, test separately to determine how the query engine handles nulls during numeric comparisons.

Parameters should use `Integer`, matching `Customer.age`. Do not pass the string `"25"` relying on implicit conversion, as adapters/converters may behave differently.

## 9. Testing the In Operator

`In` finds entities whose property value belongs to a given collection:

```java
@Test
void findsCustomersInSelectedStatuses() {
    assertEquals(
            Set.of("c-01", "c-02", "c-03", "c-04", "c-05"),
            ids(repository.findByStatusIn(
                    List.of("ACTIVE", "SUSPENDED")
            ))
    );
}
```

Additionally test:

- An empty input collection.
- A collection with a single value.
- A value not present in the data.
- A collection containing null elements if the API and domain permit it.
- A collection with duplicate values.

Behavior with empty collections or null elements can depend on the query engine. Tests should state the application's expected result and verify it on the real adapter.

## 10. Distinguishing Null, Empty String, and Missing Values

In Java entities, an unassigned reference-type field normally has value `null`. An empty string `""` is a String value of length 0, distinct from null.

With the fixture above:

| `nickname` State | ID |
|---|---|
| Has value | `c-01`, `c-04` |
| Null | `c-02`, `c-05` |
| Empty string | `c-03` |

`IsNull` queries should only represent null conditions; do not equate them with empty strings or whitespace-only strings. If a document-backed store distinguishes a missing field from a field with a null value, "missing" semantics may differ. A plain Java entity does not necessarily preserve that distinction after mapping.

## 11. Testing IsNull and IsNotNull

Repository declarations:

```java
Iterable<Customer> findByNicknameIsNull();

Iterable<Customer> findByNicknameIsNotNull();
```

Tests:

```java
@Test
void findsCustomersWithNullNickname() {
    assertEquals(
            Set.of("c-02", "c-05"),
            ids(repository.findByNicknameIsNull())
    );
}

@Test
void findsCustomersWithNonNullNicknameIncludingEmptyString() {
    assertEquals(
            Set.of("c-01", "c-03", "c-04"),
            ids(repository.findByNicknameIsNotNull())
    );
}
```

The second test confirms that an empty string counts as non-null. If the application also wants to exclude empty strings, an extra condition is required, such as comparing not equal to `""` if supported by query methods/the adapter.

## 12. Testing Null Arguments in Query Methods

Spring Data query derivation often defines a null argument for an equality condition as a null check. For example, `findByNickname(null)` may be parsed as `nickname IS NULL`. However, verify the behavior of your KeyValue module/adapter and version instead of guessing.

You can additionally declare:

```java
Iterable<Customer> findByNickname(String nickname);
```

And write a dedicated test:

```java
@Test
void nullArgumentForEqualityIsHandledAsExpected() {
    assertEquals(
            Set.of("c-02", "c-05"),
            ids(repository.findByNickname(null))
    );
}
```

If the application wants clear and readable semantics, `findByNicknameIsNull()` usually communicates intent better than passing null into an equality method. Do not use `findByNicknameNot(null)` as an ambiguous expression; use a null-specific method if supported.

## 13. Testing Nested Property Paths

Property paths let query methods traverse from the root entity to properties of nested objects. For `Customer.address.city`, you can declare:

```java
Iterable<Customer> findByAddress_City(String city);
```

Test:

```java
@Test
void findsCustomersByNestedCity() {
    assertEquals(
            Set.of("c-01", "c-03"),
            ids(repository.findByAddress_City("Da Nang"))
    );
}
```

The underscore in the method name clarifies the property boundary: `address` then `city`. This syntax helps when the parser could split property names in multiple ways or when expressing a nested path explicitly.

Nested property queries must be tested on the specific adapter. One query engine may resolve property paths via mapping metadata; another adapter may have limits with nested objects, collections, or custom types. Do not assume nested path support just because the method name compiles.

## 14. Testing Null Parent Objects and Null Nested Fields

The following two cases differ:

- `address == null`: the parent object does not exist.
- `address != null` while `address.city == null`: the parent object exists, the child field is null.

The fixture has `c-04` with `address == null` and `c-05` with `address.city == null`. You can declare methods:

```java
Iterable<Customer> findByAddressIsNull();

Iterable<Customer> findByAddress_CityIsNull();
```

Testing null parent:

```java
@Test
void findsCustomersWithNullAddress() {
    assertEquals(Set.of("c-04"), ids(repository.findByAddressIsNull()));
}
```

Testing null nested field:

```java
@Test
void findsCustomersWithNullNestedCity() {
    // Verify adapter semantics: null city inside an existing Address,
    // and how a completely null parent Address is handled.
    Set<String> actual = ids(repository.findByAddress_CityIsNull());

    assertTrue(actual.contains("c-05"));
    // Add an assertion for c-04 according to the chosen and verified semantics.
}
```

Do not hardcode an expectation for `c-04` before verifying how the query engine handles `address.city` when `address` is null. Some adapters treat an unreachable path as non-matching; others treat it as a null value or throw an error. Turn this behavior into an intentional contract test.

If the domain wants "city missing or address missing" treated as one group, you can run two separate queries and union the IDs in the service, or use a query expression supported by the adapter. If you need to distinguish the two states, keep separate assertions for parent and child.

## 15. Testing Nested Properties with Criteria

When dynamic queries are needed, you can use `Criteria` and `KeyValueQuery` instead of creating many method names. Illustrative example:

```java
Criteria criteria = Criteria.where("address.city").is("Da Nang");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Iterable<Customer> result =
        keyValueTemplate.find(query, Customer.class);
```

The path `address.city` must be understood by the query engine as a nested property. Path syntax and nested-field support depend on the version/module; verify via integration tests just like query methods. If the adapter does not support nested paths, consider flattening the queried fields or maintaining an appropriate projection/index.

## 16. Testing Property Path Errors and Parameter Types

A method name referencing a non-existent property can prevent the repository from initializing or fail when parsing the query method. Have a test that boots the application context to catch configuration errors early.

For example, if the entity has `age`, declaring `findByYears(Integer years)` on the repository is wrong when no `years` property exists. Similarly, `findByAgeGreaterThan("18")` should not be used when `age` is an `Integer`.

Verify:

1. The property exists and is spelled properly.
2. Parameters have types compatible with the property.
3. Parameter count and order match the properties in the method name.
4. Nested paths traverse the right objects and child fields.
5. Query methods are parsed by Spring on context startup.
6. Operators behave properly when executed against the real adapter.

## 17. Order-Independent Result Comparisons

If a repository method returns `Iterable`, do not assume element ordering. For query operator tests, compare ID sets:

```java
private Set<String> ids(Iterable<Customer> customers) {
    Set<String> result = new HashSet<>();
    customers.forEach(customer -> result.add(customer.getId()));
    return result;
}
```

Only assert order if the method accepts `Sort` or the query API explicitly specifies sorting. When testing sorting, add a unique secondary tie-breaker such as ID to avoid flaky tests when multiple entities share the same sort value.

## 18. Recommended Test Matrix

| Group | Test Case | What to Verify |
|---|---|---|
| Equality | Matching value | Returns only entities with equal value |
| Equality | No matching value | Returns empty result |
| Not | Different value | Not confused with null checks |
| Numeric | GreaterThan/LessThan | Compares types and boundaries properly |
| Range | Between | Clarifies inclusive/exclusive semantics |
| Collection | In with multiple values | Correct result set, order-independent |
| Null | IsNull | Selects null fields |
| Null | IsNotNull | Retains empty strings if considered non-null |
| Null argument | Equality method receives null | Confirms module/adapter interpretation |
| Nested | Both parent and child have values | Resolves property path properly |
| Nested null | Null parent | Do not assume behavior; verify contract |
| Nested null | Parent present, child null | Distinguished from null parent |
| Mapping | Wrong property or wrong type | Error caught at the appropriate stage |
| Isolation | Reset fixture | No dependency on test order or other test data |

## 19. Organizing Tests by Layer

Tests should be separated by goal:

- **Service unit tests:** use mocks to verify the service passes the right conditions and handles results and exceptions properly.
- **Repository integration tests:** initialize Spring Data repositories with a real Map adapter to verify method parsing and query semantics.
- **Adapter contract tests:** if a custom adapter exists, run the same suite of operator, null, nested path, and keyspace tests on that adapter.
- **Application context tests:** verify repository interfaces, property paths, and template configuration can initialize.
- **Backend integration tests:** when switching to a remote store, re-run tests needed to verify serialization, nulls, indexes, and query behavior on the real backend.

Do not use mocks as a substitute for query engine integration tests. Mocks are great for service logic, but cannot prove that operators or nested properties execute accurately.

## 20. Common Query Testing Mistakes

| Symptom | Possible Cause | How to Resolve |
|---|---|---|
| Test returns extra stale records | Shared Map and uncleaned fixture | Reset keyspace before each test or create a dedicated adapter |
| Test only passes when run alone | Depends on order or previous test state | Make fixtures independent, avoid global data |
| `Not` returns unexpected results with null | Unverified assumption about null semantics | Separate `Not` and `IsNull`/`IsNotNull` tests |
| `IsNotNull` skips empty strings by wrong assumption | Confusing empty string with null | Add separate fixture and assertions |
| Nested query finds no entities | Wrong property path or unsupported by adapter | Check field names, underscores, and adapter |
| Nested query throws on null parent | Query engine path traversal is not null-safe | Test null parent separately and choose appropriate semantics |
| Test depends on Map order | Comparing Lists without guaranteed ordering | Compare ID Sets or specify `Sort` |
| Method fails to parse | Invalid keyword/property | Check context startup and API version |
| Mock test passes but real query fails | Mock does not execute query engine | Add repository integration test |

## 21. Checklist Before Accepting a Query Method

| Question | Required Evidence |
|---|---|
| Does the property exist on the entity? | Mapping and method name match |
| Are parameter types correct? | No reliance on implicit conversion |
| Is the operator supported? | Integration test with real adapter |
| Are null semantics clear? | Tests for null, non-null, and empty string |
| Does the nested path work? | Tests for parent/child and explicit path |
| How is a null parent handled? | Separate contract test for nested nulls |
| Does the result contain the exact ID set? | Order-independent assertions |
| Is the fixture isolated? | Data reset or fresh adapter per test |
| Is it checked at context startup? | Repository method parses successfully |
| Do other adapters share the same behavior? | Run contract tests on every supported adapter |

Testing operators, nulls, and nested properties must run on repositories with the actual adapter. Equality, Not, range, and In must be verified with boundary values; null must be separated from empty strings and missing-field states; nested paths must separately test null parent and null child cases. When comparing results, use ID sets unless ordering is explicitly specified. These contract tests catch discrepancies between query derivation, mapping metadata, and adapter execution before queries are used in business logic.
