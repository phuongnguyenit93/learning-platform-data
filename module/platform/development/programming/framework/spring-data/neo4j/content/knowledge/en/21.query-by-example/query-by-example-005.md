# String Matching, Case Sensitivity, and Per-Field Customization

## Lesson Objectives

Query by Example (QBE) lets you create queries from a sample object (probe) instead of writing long method names or hand-crafted Cypher. When searching by strings, Spring Data Neo4j (SDN) can use `ExampleMatcher` to determine how matching works: exact match, starts with, ends with, or contains a substring. The matcher also lets you specify whether matching is case-sensitive or case-insensitive, globally or customized per individual property.

This lesson walks through creating probes, configuring `ExampleMatcher`, combining multiple conditions, handling null values and primitives, and executing via a repository. You will learn how to choose matching modes per field, test real behavior on Neo4j, and recognize when QBE is no longer suitable for a query requirement.

## 1. The Three Core Components of Query by Example

QBE consists of three core components:

- **Probe:** the domain object whose populated properties serve as search criteria.
- **ExampleMatcher:** defines how matching works, how nulls and case sensitivity are handled, and per-property customizations.
- **Example:** combines the probe and matcher into an object that the repository uses to generate the query.

Example user management application:

```java
@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String firstName;

    private String lastName;

    private String email;

    private String city;

    private Integer age;

    // Constructors, getters, and setters omitted.
}
```

The repository needs to implement `QueryByExampleExecutor<Person>`:

```java
public interface PersonRepository
        extends Neo4jRepository<Person, Long>,
                QueryByExampleExecutor<Person> {
}
```

Creating a probe with only a first name:

```java
Person probe = new Person();
probe.setFirstName("Minh");

Example<Person> example = Example.of(probe);
Iterable<Person> people = personRepository.findAll(example);
```

Properties with `null` values are ignored by default. Therefore, the probe above only sets a condition on `firstName`; `lastName`, `email`, `city`, and `age` do not participate in the condition.

`Example` and `ExampleMatcher` are immutable. Configuration methods such as `withStringMatcher()`, `withIgnoreCase()`, and `withMatcher()` return a new matcher. Assign the returned result to a variable so the configuration takes effect.

## 2. How Conditions in a Probe Are Combined

By default, `ExampleMatcher.matching()` (equivalent to `matchingAll()`) requires all predicates generated from populated properties to match. You can think of this as an AND across conditions.

```java
Person probe = new Person();
probe.setFirstName("Minh");
probe.setCity("Hanoi");

Example<Person> example = Example.of(
        probe,
        ExampleMatcher.matching()
);
```

This query finds people whose first name matches `Minh` and whose city matches `Hanoi` using the store's default string matching mode.

If the business logic only needs to match at least one of the provided criteria, use `matchingAny()`:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAny();

Example<Person> example = Example.of(probe, matcher);
```

Then the predicates are combined with OR. Only properties with values in the probe generate predicates; `matchingAny()` does not turn null fields into conditions.

| Configuration | Meaning |
|---|---|
| `matching()` or `matchingAll()` | All predicates must match (AND) |
| `matchingAny()` | Only one predicate needs to match (OR) |

QBE fits flat conditions of the form "all fields match" or "any of the fields match". It cannot express arbitrary complex condition groups such as `firstName = A OR (city = B AND age > C)`. For nested logic expressions, use custom Cypher with `@Query` or `Neo4jClient`.

## 3. String Matching Modes

`ExampleMatcher.StringMatcher` provides modes describing how strings are compared. You can configure a default mode for all string fields or override per property.

| Mode | Behavior | Probe example | Possible matching values |
|---|---|---|---|
| `DEFAULT` | Uses the store's default matching mode | `"Minh"` | Store-dependent |
| `EXACT` | String value must match exactly | `"Minh"` | `"Minh"` |
| `STARTING` | Stored value starts with the probe | `"Min"` | `"Minh Anh"` |
| `ENDING` | Stored value ends with the probe | `"Anh"` | `"Minh Anh"` |
| `CONTAINING` | Stored value contains the probe | `"Minh"` | `"Nguyen Minh Anh"` |
| `REGEX` | Matches using a regular expression | `"Min.*"` | Regex- and store-dependent |

Spring Data's QBE documentation notes that string matching support depends on each datastore. Therefore, do not assume every mode in the API is supported identically across all SDN versions. Common cases such as exact, starts-with, ends-with, and contains should be verified with integration tests on your application's SDN version; only use regex when your running backend and version explicitly support it.

### Global Configuration for All String Fields

Example finding people whose first name contains `minh`, case-insensitively:

```java
Person probe = new Person();
probe.setFirstName("minh");

ExampleMatcher matcher = ExampleMatcher.matching()
        .withStringMatcher(ExampleMatcher.StringMatcher.CONTAINING)
        .withIgnoreCase();

Example<Person> example = Example.of(probe, matcher);

Iterable<Person> people = personRepository.findAll(example);
```

`withStringMatcher(CONTAINING)` applies contains matching to `String` properties participating in the probe. `withIgnoreCase()` sets case-insensitive matching by default for eligible string properties.

You can use `STARTING` when building prefix search, such as name suggestions as a user types the first few characters. `ENDING` is useful when business logic searches by suffix. `EXACT` fits values that require a full match such as classification codes or emails when application policy requires exact comparison.

### Customizing Mode per Field

Not every field needs the same matching strategy. For example, a first name might match partially and case-insensitively, while an email must match exactly and case-sensitively:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
        .withMatcher("firstName",
                match -> match.contains().ignoreCase())
        .withMatcher("email",
                match -> match.exact().caseSensitive());
```

You can configure multiple matchers per property:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
        .withMatcher("firstName",
                match -> match.startsWith().ignoreCase())
        .withMatcher("lastName",
                match -> match.endsWith().caseSensitive())
        .withMatcher("email",
                match -> match.exact().caseSensitive());
```

In the example above:

- `firstName` starts with the probe string and ignores case differences.
- `lastName` ends with the probe string and is case-sensitive.
- `email` is matched exactly and case-sensitively.

The name in `withMatcher("firstName", ...)` is the entity's Java property, not the Neo4j label or physical property name. If the entity uses `@Property("first_name")` for the Java field `firstName`, the matcher still references `firstName`.

## 4. Case Sensitivity at the Global Matcher and Per-Property Levels

By default in `ExampleMatcher`, ignore case is not enabled; the default configuration is case-sensitive. You can change the default for all string properties:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
        .withIgnoreCase();
```

Or specify it explicitly:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
        .withIgnoreCase(false);
```

If you only want to ignore case for certain fields, pass a list of properties:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
        .withIgnoreCase("firstName", "city");
```

A property-level matcher can override the global default:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
        .withStringMatcher(ExampleMatcher.StringMatcher.CONTAINING)
        .withIgnoreCase()
        .withMatcher("email",
                match -> match.exact().caseSensitive());
```

In this configuration, string fields inherit contains mode and ignore case. `email` specifically uses exact and case-sensitive matching. Property-level configuration has higher priority than the matcher's default configuration.

Note: `ignoreCase()` is a Spring Data option. The final result still depends on the store's condition translation capability and the SDN version. With Neo4j, test with data containing `Minh`, `MINH`, and `minh` to confirm the expected behavior. If your system has special normalization requirements for Vietnamese diacritics or locale rules, test separately because ignoring case does not mean stripping accents.

## 5. Combining Global and Per-Property Matchers

A user search screen might have rules such as:

- First name starts with the entered string, case-insensitively.
- Last name contains the entered string, case-insensitively.
- Email matches exactly and case-sensitively.
- City matches exactly according to the matcher default.

This can be configured as follows:

```java
Person probe = new Person();
probe.setFirstName("an");
probe.setLastName("ng");
probe.setEmail("An@example.com");
probe.setCity("Hanoi");

ExampleMatcher matcher = ExampleMatcher.matching()
        .withIgnoreCase()
        .withMatcher("firstName",
                match -> match.startsWith().ignoreCase())
        .withMatcher("lastName",
                match -> match.contains().ignoreCase())
        .withMatcher("email",
                match -> match.exact().caseSensitive())
        .withMatcher("city",
                match -> match.exact());

Example<Person> example = Example.of(probe, matcher);
Iterable<Person> result = personRepository.findAll(example);
```

Because the matcher uses `matching()`, a person is returned only when all configured conditions match. `email` remains case-sensitive even though the global matcher enabled ignore case, because property-level configuration overrides the default.

Keep matchers close to the search rules of the screen or use case. If a service method must handle several different rule sets, you can create separate `ExampleMatcher` builder helpers to avoid duplicating configuration and make testing easier.

## 6. Ignoring Properties and Handling Nulls

QBE ignores properties with a `null` value by default. This allows the probe to only set fields that the user entered.

```java
Person probe = new Person();
probe.setFirstName("Lan");
// lastName, email, city, and age remain null.

Example<Person> example = Example.of(probe);
```

If you need to ignore a property even when it has a value, use `withIgnorePaths()`:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
        .withIgnorePaths("id", "age");

Example<Person> example = Example.of(probe, matcher);
```

A common point of confusion is that primitive fields like `int`, `long`, and `boolean` always have default values such as `0` or `false`, so QBE treats them as populated properties and includes them in the condition unless ignored. For dynamic search probes, prefer wrapper types such as `Integer`, `Long`, and `Boolean` so an unspecified state can be represented as `null`.

If you want to find nodes that have no value for a property, you can instruct the matcher to include nulls in the criteria:

```java
ExampleMatcher matcher = ExampleMatcher.matching()
        .withIncludeNullValues();
```

Only use `withIncludeNullValues()` when null is genuinely a search condition. In Neo4j, a property with no value is represented by the property not existing on the node; test QBE results with missing-property data on the exact SDN version you use. Do not enable include-null globally for ordinary search probes if you do not want to add unintended null conditions.

## 7. Complete Example in a Service

You can encapsulate probe and matcher creation in a service so the controller only passes the search criteria:

```java
@Service
public class PersonSearchService {

    private final PersonRepository personRepository;

    public PersonSearchService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    public Iterable<Person> search(String name, String email) {
        Person probe = new Person();
        probe.setFirstName(name);
        probe.setEmail(email);

        ExampleMatcher matcher = ExampleMatcher.matching()
                .withIgnorePaths("id", "age")
                .withMatcher("firstName",
                        match -> match.contains().ignoreCase())
                .withMatcher("email",
                        match -> match.exact().caseSensitive());

        Example<Person> example = Example.of(probe, matcher);

        return personRepository.findAll(example);
    }
}
```

If `name` is `null`, the `firstName` condition is ignored. If `email` is `null`, the email condition is also ignored. When both are null, the probe has no string conditions left and may return a very large number of people. Therefore, the service should enforce minimum criteria before execution, such as requiring at least one search field to be provided.

When you only want one result, you can use `findOne(example)`; this method expects at most one result and throws an error if multiple matching results exist. For general searches that may return multiple people, use `findAll(example)` or the fluent API to limit, sort, and paginate.

## 8. When Is QBE No Longer Suitable?

QBE fits search forms with independent conditions on properties of a single entity. It is not a general-purpose query language for all graph structures.

Consider custom Cypher when you need:

- Nested OR conditions or complex AND/OR groups.
- Traversals across multiple relationships with conditions on both nodes and relationships.
- Filtering by path length or specialized graph structures.
- Regex matching or string operators not yet supported in your SDN version.
- Optimizing a query that needs explicit control over indexes, projections, or execution plans.

For example, finding people whose first name contains a piece of text and who have an order exceeding a certain amount requires traversing the `PLACED` relationship:

```cypher
MATCH (p:Person)-[:PLACED]->(o:Order)
WHERE toLower(p.firstName) CONTAINS toLower($namePart)
  AND o.total > $minimumTotal
RETURN DISTINCT p
```

This is a graph query with conditions on both a node and a related node; QBE on a single `Person` probe cannot directly express all of these rules. Using `@Query` or `Neo4jClient` is clearer.

## 9. Testing String Matching Modes

Do not merely test that the repository returns results. Create data with clear differences in prefixes, suffixes, substrings, and uppercase/lowercase letters.

Example dataset:

| ID | firstName | email |
|---|---|---|
| 1 | Nguyen Minh Anh | Minh@example.com |
| 2 | MINH Hoang | minh@example.com |
| 3 | Hoang An | an@example.com |
| 4 | Lan Minh | lan@example.com |

With probe `firstName = "minh"` and matcher `CONTAINING` + ignore case, nodes 1, 2, and 4 can match. With matcher `STARTING` + ignore case, node 2 matches while nodes 1 and 4 do not. With matcher `ENDING` + case-sensitive for `"Minh"`, node 4 matches if the value ends with exact `Minh`.

Integration test skeleton:

```java
@DataNeo4jTest
class PersonQueryByExampleTest {

    @Autowired
    private PersonRepository personRepository;

    @Test
    void shouldMatchNameContainsIgnoringCase() {
        Person probe = new Person();
        probe.setFirstName("minh");

        ExampleMatcher matcher = ExampleMatcher.matching()
                .withMatcher("firstName",
                        match -> match.contains().ignoreCase());

        Iterable<Person> result = personRepository.findAll(
                Example.of(probe, matcher));

        // Verify that IDs 1, 2, and 4 are returned.
    }
}
```

You should add tests for:

1. `EXACT` and `caseSensitive()`.
2. `STARTING`, `ENDING`, and `CONTAINING`.
3. The same property with `ignoreCase()`.
4. Global matcher overridden by a per-property matcher.
5. Null properties ignored by default.
6. Default primitive included in conditions.
7. `matching()` and `matchingAny()` producing different results.
8. Regex if the application actually uses it and the SDN version supports it.

If string behavior changes after upgrading SDN or Neo4j, these tests help catch differences early. For performance-critical queries, also inspect the generated Cypher and run `PROFILE` on representative data.

## 10. Common Errors

| Error | Cause | Resolution |
|---|---|---|
| Exact search returns too few results | Using default or `EXACT` mode when partial matching is needed | Choose `CONTAINING`, `STARTING`, or `ENDING` |
| Results differ between uppercase and lowercase | Ignore case is not enabled | Use `withIgnoreCase()` or per-property `ignoreCase()` |
| Global ignore case enabled, yet email still needs to be case-sensitive | Global default applies to all string fields | Override email with `caseSensitive()` |
| Property not filtered despite probe having a value | Property is listed in `withIgnorePaths()` | Check the list of ignored properties |
| Probe automatically adds an age = 0 condition | Entity uses primitive `int` | Use `Integer` or ignore the path |
| Cannot find node because another field accidentally participates | Probe has another property assigned a value | Create a dedicated probe and ignore unrelated properties |
| Expecting QBE to handle complex OR groups | QBE only supports simple predicate combinations | Use custom Cypher |
| Using regex and query does not behave as expected | Backend or SDN version does not support that mode | Check documentation and integration tests; use `@Query` if needed |
| Expecting null to be included in conditions by default | Nulls are ignored by default | Enable `withIncludeNullValues()` only when genuinely needed |

## 11. Self-Check

1. What roles do Probe, ExampleMatcher, and Example play in QBE?
2. How does `matching()` differ from `matchingAny()`?
3. How do `CONTAINING`, `STARTING`, and `ENDING` differ?
4. How do you configure ignore case for all string properties?
5. How do you make only `firstName` case-insensitive while `email` remains case-sensitive?
6. Why can a per-property matcher override the default matcher?
7. Why can an `int` field accidentally create a search condition for 0?
8. When should you switch from QBE to custom Cypher?

Create a `Person` probe with `firstName` and `email`. Write a matcher using case-insensitive contains for the first name and case-sensitive exact match for the email. Create data with uppercase names, lowercase names, and emails with differing casing; run the query and confirm each field follows its own matcher. Then change the global matcher to `matchingAny()` to observe how the condition combination changes.

## References

- [Spring Data Neo4j — Query by Example](https://docs.spring.io/spring-data/neo4j/reference/query-by-example.html)
- [Spring Data Commons — ExampleMatcher API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/domain/ExampleMatcher.html)
- [Spring Data Commons — GenericPropertyMatcher API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/domain/ExampleMatcher.GenericPropertyMatcher.html)
