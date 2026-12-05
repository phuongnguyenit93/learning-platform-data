# Creating a Probe, Example, and ExampleMatcher

Query by Example (QBE) is a way to generate queries from a sample object instead of writing query conditions for every case. The application creates a probe containing the values to search for, configures an `ExampleMatcher` to define how matching works, packages those two components into an `Example`, and passes it to the repository.

In the `SPRING_DATA_NEO4J` module, QBE is useful when a search screen lets users enter several optional criteria such as name, email, status, or active flag. Spring Data Neo4j uses entity metadata to generate the corresponding Cypher query. This reduces query string concatenation, though it is best suited for simple property conditions; queries with multiple relationship branches or nested logic still require a different approach.

## 1. The Four Components of Query by Example

QBE consists of four main concepts:

| Component | Role |
|---|---|
| Probe | The domain object containing the sample values to search for |
| `ExampleMatcher` | Defines how matching works, `null` handling, case sensitivity, and ignored properties |
| `Example` | Packages the probe and matcher into an immutable search criteria object |
| `FetchableFluentQuery` | An API for customizing result retrieval such as sorting, limiting, pagination, or projection |

Usage flow:

```mermaid
flowchart LR
    A[Search input] --> B[Create Person probe]
    B --> C[ExampleMatcher]
    C --> D[Example.of probe + matcher]
    D --> E[PersonRepository]
    E --> F[Spring Data Neo4j]
    F --> G[Cypher and Neo4j]
    G --> H[Entity or projection]
```

For example, a user enters a name containing `An` and status `ACTIVE`. The application creates a sample `Person` with only those two values. The matcher specifies that the name is matched using contains and the status is matched exactly. The remaining fields are excluded from the condition if the probe keeps them `null` and the matcher uses default handling.

## 2. Preparing the Domain Entity and Repository

Use a `Person` entity with simple properties to illustrate:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
    private String email;
    private PersonStatus status;

    // Use Boolean to distinguish an unspecified criterion from false.
    private Boolean active;

    public Person() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public PersonStatus getStatus() {
        return status;
    }

    public void setStatus(PersonStatus status) {
        this.status = status;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

```java
public enum PersonStatus {
    ACTIVE,
    INACTIVE,
    SUSPENDED
}
```

Repository extending `Neo4jRepository`:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, Long> {
}
```

`Neo4jRepository` already includes `QueryByExampleExecutor`, so methods accepting `Example` such as `findAll(example)`, `findOne(example)`, `count(example)`, `exists(example)`, and the fluent API `findBy(example, ...)` are available out of the box. You do not need to write your own implementation for basic QBE operations.

The `Long` ID type in the repository must match the `@Id` field of `Person`. In this example, the ID is assigned by Neo4j via `@GeneratedValue`; when a new probe is created, `id` is `null` and is therefore excluded from the search criteria by default. You can explicitly ignore `id` in the matcher to make the intent of searching by business criteria clear.

## 3. Creating a Simple Probe and Example

A probe is an instance of the domain entity. Only set values for the fields you want to use as criteria:

```java
import org.springframework.data.domain.Example;
import java.util.List;

Person probe = new Person();
probe.setName("An");

Example<Person> example = Example.of(probe);

List<Person> people = personRepository.findAll(example);
```

With the default matcher, non-`null` properties of the probe are used as conditions. Strings are matched according to the store's default; other types such as enums, numbers, booleans, and temporal types are matched exactly.

If the probe only has `name = "An"`, the result will be `Person` nodes whose name matches exactly according to the store default. It does not automatically infer that the user wants to search for names containing `An`; for substring matching, you must configure an `ExampleMatcher`.

`Example` and `ExampleMatcher` are immutable. Matcher configuration methods return a new matcher, so retain the result of the configuration chain. After creating an `Example`, mutating the probe object externally is not a safe way to update the condition; create a new probe and example when you need a different set of criteria.

## 4. Handling Null and Primitive Properties

By default, properties with a `null` value in the probe are ignored. This fits search forms with many optional fields:

```java
Person probe = new Person();
probe.setName("An");
probe.setStatus(PersonStatus.ACTIVE);
// email and active remain null, so they are excluded from the default condition.

Example<Person> example = Example.of(probe);
```

The resulting condition means:

```text
name = "An"
AND status = ACTIVE
```

Here, `null` means "do not include this property in the condition", not "find nodes where the property does not exist". If you want to match null properties, enable include-null-values mode:

```java
import org.springframework.data.domain.ExampleMatcher;

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnorePaths("id")
    .withIncludeNullValues();

Example<Person> example = Example.of(probe, matcher);
```

This mode includes null properties in the matching criteria. In Neo4j, a `null` property value is treated as the property not existing; use this mode deliberately because it can cause the query to require multiple properties to be absent at the same time.

### Be Careful with Primitive Types

Primitive properties such as `boolean`, `int`, and `long` always have a default value in Java: `false`, `0`, `0L`. Because they cannot be `null`, QBE may include those default values in the condition even when the user entered no criterion.

For example:

```java
private boolean active;
```

A new probe will have `active == false`, so the condition may unintentionally search for inactive nodes. For optional search form fields, use wrapper types:

```java
private Boolean active;
private Integer age;
```

When not entered, wrapper fields can stay `null` and be ignored. When the user selects `false` or enters `0`, that value is still represented unambiguously.

## 5. Creating an ExampleMatcher with matchingAll and matchingAny

`ExampleMatcher.matchingAll()` requires all conditions included in the probe to match together. This is the default behavior and corresponds to `AND` logic:

```java
import org.springframework.data.domain.ExampleMatcher;

ExampleMatcher matcher = ExampleMatcher.matchingAll();
```

`ExampleMatcher.matchingAny()` requires at least one condition to match, corresponding to `OR` logic across predicates generated from the probe:

```java
import org.springframework.data.domain.ExampleMatcher;

ExampleMatcher matcher = ExampleMatcher.matchingAny();
```

For example, a probe with `name = "An"` and `email = "an@example.com"`:

| Matcher | Meaning |
|---|---|
| `matchingAll()` | `name` matches **and** `email` matches |
| `matchingAny()` | `name` matches **or** `email` matches |

Example searching by either piece of information:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Person probe = new Person();
probe.setName("An");
probe.setEmail("an@example.com");

Example<Person> example = Example.of(
    probe,
    ExampleMatcher.matchingAny()
);
```

Do not confuse `matchingAny()` with the ability to group conditions arbitrarily. QBE cannot express nested or complex grouped logic expressions such as `name = ? OR (status = ? AND active = true)`. When you need such condition grouping, use custom Cypher or another appropriate query tool.

## 6. Configuring String Matching Modes

`ExampleMatcher` lets you choose string matching modes globally or per individual property. Common modes:

| `StringMatcher` | Meaning with probe value `"An"` | Example matching values |
|---|---|---|
| `EXACT` | Exact match | `An` |
| `STARTING` | Starts with the probe string | `An Nguyen` |
| `ENDING` | Ends with the probe string | `Tran An` |
| `CONTAINING` | Contains the probe string | `Nguyen An Binh` |
| `REGEX` | Matches a regular expression | Depends on the expression and store support |

Example finding names containing `An`, case-insensitively:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import java.util.List;

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnorePaths("id")
    .withMatcher(
        "name",
        ExampleMatcher.GenericPropertyMatchers.contains().ignoreCase()
    );

Person probe = new Person();
probe.setName("An");

Example<Person> example = Example.of(probe, matcher);
List<Person> result = personRepository.findAll(example);
```

With per-field matchers, email can be matched exactly and case-insensitively:

```java
import org.springframework.data.domain.ExampleMatcher;

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnorePaths("id")
    .withMatcher(
        "name",
        ExampleMatcher.GenericPropertyMatchers.contains().ignoreCase()
    )
    .withMatcher(
        "email",
        ExampleMatcher.GenericPropertyMatchers.exact().ignoreCase()
    );
```

A property-level matcher takes precedence over the default configuration. If the global configuration is `CONTAINING` but the `email` property is configured as `EXACT`, email is still matched exactly.

String support depends on the store and Spring Data version. Neo4j supports common string matching modes; for regex or special conditions, verify the behavior on your deployed version and inspect the generated query. Non-string properties are normally matched exactly and do not automatically apply `contains` or `startsWith`.

## 7. Ignoring Properties and Normalizing Input

`withIgnorePaths(...)` excludes a property from the criteria even when the probe has a value set. This is useful for technical fields such as IDs or properties initialized by default:

```java
import org.springframework.data.domain.ExampleMatcher;

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnorePaths("id", "active");
```

In the example above, `id` and `active` do not participate in the query. If you want to allow users to filter by `active`, do not include it in the ignored list.

You can normalize input data before creating the probe. For example, trimming whitespace from an email:

```java
import java.util.Locale;

String normalizedEmail = emailInput == null
    ? null
    : emailInput.trim().toLowerCase(Locale.ROOT);

Person probe = new Person();
probe.setEmail(normalizedEmail);
```

`ExampleMatcher` also supports per-property value transformers to normalize probe values. However, choose one clear place responsible for normalization to avoid having the same value transformed multiple times or differently between write time and search time.

## 8. Combining Probe and Matcher in a Search Service

A service can receive optional criteria from a request, build a probe and matcher, and call the repository:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class PersonSearchService {

    private final PersonRepository people;

    public PersonSearchService(PersonRepository people) {
        this.people = people;
    }

    public List<Person> search(
        String name,
        String email,
        PersonStatus status,
        Boolean active
    ) {
        Person probe = new Person();
        probe.setName(blankToNull(name));
        probe.setEmail(blankToNull(email));
        probe.setStatus(status);
        probe.setActive(active);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnorePaths("id")
            .withMatcher(
                "name",
                ExampleMatcher.GenericPropertyMatchers.contains().ignoreCase()
            )
            .withMatcher(
                "email",
                ExampleMatcher.GenericPropertyMatchers.exact().ignoreCase()
            );

        Example<Person> example = Example.of(probe, matcher);
        return people.findAll(example);
    }

    private String blankToNull(String value) {
        return value == null || value.isBlank() ? null : value.trim();
    }
}
```

The service uses `matchingAll()`, so all provided criteria must be satisfied. `name` is matched using contains, `email` using case-insensitive exact match, while `status` and `active` are matched exactly. Criteria not provided are `null` and ignored by default.

If all four criteria are empty, the probe has no useful conditions and the query may return every `Person`. The application should clearly decide whether to allow unfiltered searches or require at least one criterion before calling the repository.

## 9. Using the Fluent API for Sorting, Limiting, and Pagination

`QueryByExampleExecutor` provides `findBy(example, queryFunction)`. The fluent API lets you customize how results are read without creating a separate query method for every variant:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Page<Person> page = personRepository.findBy(
    example,
    query -> query
        .sortBy(Sort.by("name").ascending())
        .page(PageRequest.of(0, 20))
);
```

You can limit to the first result:

```java
import org.springframework.data.domain.Sort;
import java.util.Optional;

Optional<Person> first = personRepository.findBy(
    example,
    query -> query
        .sortBy(Sort.by("name").ascending())
        .first()
);
```

Or just check the count and existence:

```java
long count = personRepository.count(example);
boolean exists = personRepository.exists(example);
```

The fluent API also supports projections, result limits, slices, scrolling, and streams depending on the Spring Data version. A stream is a resource that must be closed after processing; do not keep a stream open beyond the scope where it is needed.

## 10. Limitations of Query by Example

QBE is suitable for simple filters based on entity properties, but it does not replace all capabilities of Cypher.

| Limitation | Practical impact | How to handle |
|---|---|---|
| No support for arbitrary predicate grouping | Cannot express nested expressions like `A OR (B AND C)` | Use `@Query` or Cypher DSL |
| Not suitable for multi-branch relationship queries | Probe is not a tool for describing arbitrary graph patterns | Write Cypher explicitly expressing nodes and relationships |
| Non-string types usually match exactly | No range or flexible comparison operators across types via matcher | Use derived queries or Cypher when greater-than/less-than conditions are needed |
| String matcher support depends on the store | Do not assume all regex or collation rules behave identically | Verify the behavior of the Spring Data Neo4j and Neo4j versions in use |
| Primitives always have a default value | `false` or `0` can accidentally become a criterion | Use wrappers such as `Boolean` and `Integer` for optional filters |
| Nulls are ignored by default | Cannot find nodes missing a property without enabling include-null | Use `withIncludeNullValues()` when a null condition is genuinely needed |

For example, if you need to find a `Person` who has friends with the same status or matches one of several relationship patterns, QBE is not the right tool. Write Cypher with `MATCH`, `OPTIONAL MATCH`, `WHERE`, and `RETURN` to express the graph pattern accurately.

## 11. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Too few results because the name only matches exactly | Default matcher used for strings | Choose `contains()`, `startsWith()`, or `endsWith()` as needed |
| Results also include inactive people | Probe `active` is `null` so the condition is ignored | Set `Boolean.TRUE` or `Boolean.FALSE` when filtering is desired |
| Query accidentally filters `active = false` | Used primitive `boolean` with default value `false` | Use `Boolean` to represent an unspecified criterion |
| Cannot find nodes with a missing property | Nulls are ignored by default | Use `withIncludeNullValues()` if matching null is needed |
| Empty results when entering email with different casing | Exact matcher is case-sensitive by configuration | Use `ignoreCase()` if business logic is case-insensitive |
| Matcher has no effect on a property | Wrong property name in `withMatcher` or `withIgnorePaths` | Use the exact Java property name of the entity |
| Query cannot express business conditions | QBE does not support complex logic groups or relationship patterns | Switch to `@Query` or Cypher DSL |
| Searching with no criteria returns too many nodes | Probe has no properties participating in the condition | Validate at least one criterion or set a result limit |

When debugging, print or inspect the probe first, confirm which properties are non-`null`, then inspect the global matcher and per-property configuration. If the results still differ from expectations, inspect the generated query and verify the actual property values in Neo4j.

## 12. Self-Check

1. How does a Probe differ from an `Example`?
2. Why is `ExampleMatcher.matchingAll()` suitable for a search form where multiple criteria must all be satisfied?
3. How does `matchingAny()` change the logic combining properties?
4. How are `null` values in a probe handled by default?
5. Why should you use `Boolean` instead of `boolean` for an optional search criterion?
6. What is the difference between `StringMatcher.EXACT` and `StringMatcher.CONTAINING`?
7. When should you ignore `id` with `withIgnorePaths("id")`?
8. Why is QBE unsuitable for multi-branch graph conditions or complex grouped logic?

QBE helps build dynamic queries from a sample object: the probe holds the values to search for, `ExampleMatcher` determines how they match, `Example` packages both together, and the repository executes the query. Use QBE for simple property filters, handle `null` and primitive values explicitly, and switch to Cypher when business logic requires grouped conditions or complex relationship traversals.

## References

- [Spring Data Neo4j — Query by Example](https://docs.spring.io/spring-data/neo4j/reference/query-by-example.html)
- [Spring Data Neo4j — `Neo4jRepository` API](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/repository/Neo4jRepository.html)
- [Spring Data Commons — Query by Example and ExampleMatcher](https://docs.spring.io/spring-data/commons/reference/query-by-example.html)
