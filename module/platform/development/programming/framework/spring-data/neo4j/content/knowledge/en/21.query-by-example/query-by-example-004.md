# Handling Nulls, Primitive Types, and Ignoring Properties

Query by Example (QBE) in Spring Data Neo4j lets you create search conditions from a sample entity (probe) instead of writing a separate query for every filter combination. However, the results depend directly on the value of each property in the probe. `null` properties, primitive properties, and explicitly ignored properties carry different meanings when Spring Data generates the query.

Understanding these rules helps avoid common pitfalls such as unintentionally filtering by `0`, `false`, matching nodes with unexpected null properties, or making the search criteria overly strict. In an application using Spring Data Neo4j (SDN), you configure these rules with `ExampleMatcher` and pass the `Example` to the repository.

## 1. Probe and ExampleMatcher

A probe is an entity instance containing the values to use as search criteria. `ExampleMatcher` describes how to process those values: combining conditions with AND or OR, string handling, null inclusion, and which properties to ignore.

Example `Person` entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personId;

    private String name;
    private String city;
    private Integer age;
    private Boolean active;
    private Integer score;

    protected Person() {
    }

    public String getPersonId() { return personId; }
    public void setPersonId(String personId) { this.personId = personId; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public String getCity() { return city; }
    public void setCity(String city) { this.city = city; }
    public Integer getAge() { return age; }
    public void setAge(Integer age) { this.age = age; }
    public Boolean getActive() { return active; }
    public void setActive(Boolean active) { this.active = active; }
    public Integer getScore() { return score; }
    public void setScore(Integer score) { this.score = score; }
}
```

The repository needs to extend `Neo4jRepository` to work with the entity and support QBE operations:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
}
```

Creating the probe and Example:

```java
import java.util.List;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Person probe = new Person();
probe.setCity("Da Nang");
probe.setActive(true);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("personId", "score");

Example<Person> example = Example.of(probe, matcher);
List<Person> people = personRepository.findAll(example);
```

In this example, `city` and `active` are the search criteria. `personId` and `score` are ignored. Other reference properties that are `null` are also ignored by default.

## 2. How Are Nulls Handled?

By default, QBE ignores reference properties with a `null` value in the probe. Therefore, an unset field does not automatically become an `IS NULL` condition.

For example:

```java
import java.util.List;

import org.springframework.data.domain.Example;

Person probe = new Person();
probe.setCity("Da Nang");
probe.setAge(30);

Example<Person> example = Example.of(probe);
List<Person> people = personRepository.findAll(example);
```

The active conditions are `city = 'Da Nang'` and `age = 30`. The `name` and `active` reference properties are null and ignored. Thus, results can include people in Da Nang aged 30 with various `name` and `active` values.

This is useful behavior for search forms: users only enter the fields they want to filter on, and blank fields do not participate in the query.

### Including Nulls with withIncludeNullValues()

If business logic needs to find nodes where a property genuinely has no value, you can tell the matcher to include nulls:

```java
import java.util.List;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Person probe = new Person();
probe.setCity("Da Nang");
probe.setName(null);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIncludeNullValues()
        .withIgnorePaths("personId", "age", "active", "score");

Example<Person> example = Example.of(probe, matcher);
List<Person> people = personRepository.findAll(example);
```

With this configuration, `city` is matched against the provided value and `name` is used as a null condition. The remaining properties are explicitly ignored to avoid accidentally including their null values in the condition.

In a graph, both a missing property and a property removed via `REMOVE` are treated as having no value when checking for null. Therefore, null conditions in QBE are suitable for finding nodes that do not yet have the corresponding property.

`withIncludeNullValues()` affects all non-ignored null reference properties in the probe. If you enable this option without checking other fields, the search condition can become overly strict. Use `withIgnorePaths(...)` for null properties that were simply not supplied by the user.

## 3. Distinguishing Null, Empty String, and Default Values

Null is not the same as an empty string or zero. With default null-ignoring behavior, a `String` property with value `null` does not participate in the condition; however, `""` is a real string value and can be used as a matching criterion.

Similarly:

| Value in probe | Property type | Default behavior |
|---|---|---|
| `null` | `String`, `Integer`, `Boolean` | Property is ignored |
| `""` | `String` | Treated as a string value and matched |
| `0` | `Integer` or `int` | Treated as a value and matched |
| `false` | `Boolean` or `boolean` | Treated as a value and matched |

If a web form uses an empty string to represent "not entered", the request conversion layer should normalize empty strings to null before creating the probe, or proactively ignore that field in the matcher. Do not expect QBE to automatically treat `""` as null.

## 4. Primitive Types Always Have Default Values

Java primitives cannot hold null. When a new object is created, primitive fields are assigned default values:

- `int`, `long`, `short`, `byte` have value `0`.
- `boolean` has value `false`.
- `double` and `float` have value `0.0`.
- `char` has value `\u0000`.

QBE sees these values as real values in the probe and cannot tell whether they were entered by the user or initialized automatically by Java. Therefore, an unset `int age` field can still generate a condition searching for `age = 0`.

An example that easily produces incorrect results:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("LegacyPerson")
public class LegacyPerson {

    @Id
    private String personId;

    private int age;
    private boolean active;
}
```

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface LegacyPersonRepository
        extends Neo4jRepository<LegacyPerson, String> {
}
```

```java
import java.util.List;

import org.springframework.data.domain.Example;

LegacyPerson probe = new LegacyPerson();
Example<LegacyPerson> example = Example.of(probe);
List<LegacyPerson> people = legacyPersonRepository.findAll(example);
```

If an entity with similar primitive fields is used as a probe, `age` defaults to `0` and `active` defaults to `false`. Both values can be included in the condition even though the user has not chosen an age or status.

### Prefer Wrapper Types for Optional Filters

If a property may be omitted in a search form, use wrappers such as `Integer`, `Long`, or `Boolean` instead of primitives:

```java
private Integer age;
private Boolean active;
```

Wrappers can hold null, so QBE ignores unset fields by default. When a user actually selects `age = 0` or `active = false`, the application can explicitly set that value on the probe.

It is not always necessary to change the domain entity types solely for QBE. If a property is mandatory in the domain and must remain a primitive, you can keep the entity as is and configure `withIgnorePaths("age", "active")` in cases where default values should not be used as conditions. A dedicated search DTO with wrapper types is also a good choice when the form has multiple input states.

## 5. Ignoring Properties with withIgnorePaths()

`withIgnorePaths(...)` instructs the matcher not to use the specified properties when building conditions from the probe. The names passed are the Java entity property names, not Neo4j label or relationship type names.

For example, ignoring identifier and score:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("personId", "score");
```

Then, even if `personId` or `score` has a value set on the probe, those fields do not participate in the QBE condition.

This is useful in the following cases:

1. Ignoring the ID because the probe's ID is not a search criterion.
2. Ignoring primitive fields that have default values but were not selected by the user.
3. Ignoring technical or application-internal fields.
4. Reusing a shared probe across multiple use cases where each use case has a different set of criteria.

Matchers are immutable: `with...` methods return a new matcher. Retain the returned result rather than calling the method and discarding the return value:

```java
ExampleMatcher base = ExampleMatcher.matchingAll();
ExampleMatcher withoutScore = base.withIgnorePaths("score");
```

In this example, `base` is unchanged; `withoutScore` is a new matcher with the additional rule to ignore `score`.

## 6. Combining Include-Null and Ignore-Paths

Both options can be used together. `withIncludeNullValues()` brings null reference fields into the condition; `withIgnorePaths(...)` excludes fields you do not want evaluated, even if they have values.

```java
import java.util.List;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Person probe = new Person();
probe.setCity("Da Nang");
probe.setName(null);
probe.setActive(false);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIncludeNullValues()
        .withIgnorePaths("personId", "age", "score");

Example<Person> example = Example.of(probe, matcher);
```

Meaning:

- `city` must equal `Da Nang`.
- `name` must be null or lack the property.
- `active` must equal `false`; this is an explicitly assigned Boolean value, not null.
- `personId`, `age`, and `score` do not participate in the condition.

Read the probe and matcher together as a complete filter. Do not look only at field values; consider both the null handler and ignore paths to understand the final condition.

## 7. Ignoring Properties per Use Case

You can define different matchers for different search types without modifying the entity.

Example searching contacts only by name and city:

```java
ExampleMatcher contactMatcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("personId", "age", "active", "score");
```

Example finding active people by city without filtering by age:

```java
Person probe = new Person();
probe.setCity("Da Nang");
probe.setActive(true);

ExampleMatcher activeMatcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("personId", "age", "score");
Example<Person> activeExample = Example.of(probe, activeMatcher);
```

Example finding people with `active = false`:

```java
Person probe = new Person();
probe.setActive(false);

ExampleMatcher inactiveMatcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("personId", "name", "city", "age", "score");
```

In the last example, `active` is the only condition. Because `Boolean` is set to `false`, the matcher matches against the false value rather than ignoring the field.

If you need to combine conditions with OR, you can use `ExampleMatcher.matchingAny()`. Nulls and ignore paths must still be evaluated under the same principles; switching from AND to OR does not automatically turn null into a value.

## 8. Combining String Rules with Nulls and Ignore Paths

Besides the null handler, the matcher can configure string matching behavior. For example, finding names containing a keyword case-insensitively while ignoring other fields:

```java
import static org.springframework.data.domain.ExampleMatcher.GenericPropertyMatchers.contains;

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("personId", "age", "active", "score")
        .withMatcher("name", contains().ignoreCase());
```

`withMatcher("name", ...)` applies the string rule only to the `name` property. Other null fields continue to be ignored by default. If `withIncludeNullValues()` is enabled, non-ignored null fields are also included in the condition, so ignore paths must be combined intentionally.

QBE fits relatively simple filters built from properties of a probe. If a use case needs complex condition groups, traversals across multiple relationship types, nested OR expressions, or specialized Cypher logic, consider repository `@Query` or `Neo4jClient` instead of forcing every requirement into `ExampleMatcher`.

## 9. Common Errors

| Error | Consequence | Resolution |
|---|---|---|
| Assuming null defaults to searching for null properties | QBE ignores null fields, returning broader results than expected | Use `withIncludeNullValues()` when a null condition is genuinely needed |
| Enabling include-null without ignoring unset fields | Multiple unintended `IS NULL` conditions are added | Ignore null fields that are not search criteria |
| Using primitives for optional filters | Default `0` or `false` becomes a condition | Use wrapper types or `withIgnorePaths()` |
| Assuming empty string equals null | `""` is still a value that gets matched | Normalize input or ignore the field when empty |
| Forgetting to ignore ID | Probe with an ID is used as an unintended condition | Add ID to `withIgnorePaths()` when not searching by ID |
| Calling `withIgnorePaths()` without keeping the new matcher | Ignore rule is not applied | Assign the returned result to the matcher variable |
| Using QBE for overly complex graph conditions | Hard to express or incompatible with QBE capabilities | Write custom Cypher using `@Query` or `Neo4jClient` |

## 10. Safe Probe Construction Workflow

When building a search form, follow this sequence:

1. Identify which fields are optional filters and use wrapper types for values that may be omitted.
2. Normalize input data; decide whether an empty string means ignore or search for an empty string.
3. Create a fresh probe for each search, avoiding reusing objects that may retain values from a previous request.
4. Identify which fields must be ignored, especially IDs, default primitive fields, and technical fields.
5. Enable include-null only when the use case truly wants to match null properties; explicitly ignore unrelated null fields.
6. Choose `matchingAll()` or `matchingAny()` according to business AND/OR logic.
7. Verify results with cases for null, `0`, `false`, empty string, and ignored fields.

Separating input normalization from `Example` creation makes search rules easier to test. If a filter has multiple states such as "don't care", "is null", and "equals specific value", a dedicated filter DTO expresses intent more clearly than a plain entity probe.

## 11. Practice Exercise

Create several `Person` nodes with different data:

```cypher
CREATE
  (:Person {personId: 'P-01', name: 'Lan', city: 'Da Nang', age: 30, active: true, score: 0}),
  (:Person {personId: 'P-02', name: 'Minh', city: 'Da Nang', age: 0, active: false, score: 10}),
  (:Person {personId: 'P-03', name: 'Hoa', city: 'Hue', age: 30, active: false, score: 0}),
  (:Person {personId: 'P-04', city: 'Da Nang', age: 30, active: true, score: 5});
```

Complete the following tasks:

1. Create a probe with only `city = "Da Nang"` and confirm that null fields are ignored by default.
2. Create a probe with `active = false` using the `Boolean` wrapper; confirm that results only include nodes with value false.
3. Create a probe with an unset `int age` field to observe how the default value `0` can become a condition.
4. Add `withIgnorePaths("age")` and compare the results.
5. Use `withIncludeNullValues()` to find people without a `name`, while ignoring other null fields.
6. Try `name = ""` and explain why it differs from `name = null`.
7. Create a matcher searching for names containing a string case-insensitively.
8. Write tests for `null`, `0`, `false`, empty string, and ignore paths.

After the exercise, you should be able to explain why wrapper types fit optional filters, when include-null is needed, and why ignore paths provide explicit control over properties that should not participate in QBE.

## Conclusion

QBE ignores null reference properties in the probe by default. `withIncludeNullValues()` includes nulls in the matching criteria, while `withIgnorePaths()` excludes specified properties from the query. Primitives always have default values such as `0` or `false`, which can create unintended conditions; use wrapper types for optional filters or ignore primitive fields when needed. Distinguish null from empty strings, configure matchers per use case, and test edge cases so that Neo4j queries accurately reflect search intent.
