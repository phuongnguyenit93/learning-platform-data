# String Matching with `Containing`, `StartingWith`, `EndingWith`, and `IgnoreCase`

Spring Data Neo4j (SDN) lets you create string search queries from repository method names. With the `Containing`, `StartingWith`, and `EndingWith` keywords, you can search for text appearing anywhere, at the beginning, or at the end of a value. Adding `IgnoreCase` performs case-insensitive matching.

These keywords express search intent directly in the repository contract without writing Cypher for common string conditions. To use them properly, you need to understand what kind of matching each keyword represents, how they combine with `IgnoreCase`, and their limitations regarding text normalization and performance.

## 1. Three basic string matching kinds

Suppose an application has `Person` nodes with a `name` property:

| Keyword | Meaning | Semantically equivalent Cypher condition |
|---|---|---|
| `Containing` | Value contains the substring anywhere | `name CONTAINS $value` |
| `StartingWith` | Value starts with the substring | `name STARTS WITH $value` |
| `EndingWith` | Value ends with the substring | `name ENDS WITH $value` |

Examples with the names `Nguyen An`, `Tran Anh`, and `An Nguyen`:

- `Containing("An")` matches names where `An` appears anywhere.
- `StartingWith("Ng")` matches names starting with `Ng`.
- `EndingWith("Anh")` matches names ending with `Anh`.

These match operations check for substrings, prefixes, or suffixes. They are not fuzzy search, do not correct typos, and are not equivalent to regular expressions.

## 2. Declaring the entity and repository

Simple entity for illustration:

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
    private boolean active;

    protected Person() {
    }

    public Person(String name) {
        this.name = name;
        this.active = true;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

The repository declares the search methods:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, Long> {

    List<Person> findByNameContaining(String fragment);

    List<Person> findByNameStartingWith(String prefix);

    List<Person> findByNameEndingWith(String suffix);
}
```

SDN parses the method name to identify the `name` property and the condition type to generate. You do not need to write `@Query` just for these three basic matching modes.

## 3. `Containing`: matching a substring anywhere

`Containing` is appropriate when the search text can appear at the start, middle, or end of the value.

```java
List<Person> findByNameContaining(String fragment);
```

Repository invocation example:

```java
List<Person> matches = personRepository.findByNameContaining("uyen");
```

This method finds `Person` nodes whose `name` contains `uyen`, such as `Nguyen An`. Semantically, the corresponding condition is:

```cypher
MATCH (p:Person)
WHERE p.name CONTAINS $fragment
RETURN p
```

`Containing` does not require the search fragment to be at a fixed position. It is well suited for search inputs where users may enter partial names or codes.

## 4. `StartingWith`: matching by prefix

`StartingWith` only matches when the value starts with the supplied text:

```java
List<Person> findByNameStartingWith(String prefix);
```

Example:

```java
List<Person> matches = personRepository.findByNameStartingWith("Ngu");
```

Semantically equivalent condition:

```cypher
MATCH (p:Person)
WHERE p.name STARTS WITH $prefix
RETURN p
```

This query pattern suits autocomplete suggestions as users type the beginning of a name, code, or title. It does not match text in the middle of a value; for that, use `Containing`.

## 5. `EndingWith`: matching by suffix

`EndingWith` matches when the value ends with the supplied text:

```java
List<Person> findByNameEndingWith(String suffix);
```

Example:

```java
List<Person> matches = personRepository.findByNameEndingWith("An");
```

Equivalent Cypher condition:

```cypher
MATCH (p:Person)
WHERE p.name ENDS WITH $suffix
RETURN p
```

Suffix matching is useful when searching for codes with a fixed ending or names following a specific convention. When searching person names, clarify whether users want to match the end of the entire string or a specific name component; derived queries only match against the value of the chosen property.

## 6. `IgnoreCase`: case-insensitive matching

By default, string matching in Cypher is case-sensitive. Add `IgnoreCase` to the method name to instruct SDN to perform case-insensitive matching:

```java
List<Person> findByNameContainingIgnoreCase(String fragment);

List<Person> findByNameStartingWithIgnoreCase(String prefix);

List<Person> findByNameEndingWithIgnoreCase(String suffix);
```

For example, `findByNameContainingIgnoreCase("AN")` can match `An Nguyen`, `nguyen an`, or `TRAN ANH` under case-insensitive comparison rules.

Semantically, the condition can be understood as converting both the property and parameter to lowercase before matching:

```cypher
MATCH (p:Person)
WHERE toLower(p.name) CONTAINS toLower($fragment)
RETURN p
```

This is a conceptual representation to understand behavior; the actual Cypher generated by SDN may vary in aliases, parameter binding, or conversion expressions depending on the version.

`IgnoreCase` only handles uppercase and lowercase differences. It does not automatically strip Vietnamese accents, normalize Unicode diacritics, or treat `a`, `á`, `ă`, and `â` as the same character. If business requirements call for accent-insensitive search, design a separate data normalization and query step.

## 7. Combining keywords in a repository

A repository can offer multiple variants so callers can choose based on search intent:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, Long> {

    List<Person> findByNameContaining(String fragment);

    List<Person> findByNameContainingIgnoreCase(String fragment);

    List<Person> findByNameStartingWithIgnoreCase(String prefix);

    List<Person> findByNameEndingWithIgnoreCase(String suffix);
}
```

The method name consists of three parts:

1. `findBy` indicates this is a search query.
2. `Name` identifies the Java property to query.
3. `Containing`, `StartingWith`, or `EndingWith` selects the match mode; `IgnoreCase` adds the case-insensitive rule.

If a Java property is mapped to a different Neo4j key via `@Property`, the derived query name still uses the Java property. For example, if a `fullName` field has `@Property("full_name")`, the method name is `findByFullNameContaining(...)`; when writing Cypher directly, you use the stored key `full_name`.

## 8. Validating search inputs

Derived queries bind parameter values rather than concatenating input strings directly into Cypher. Even so, applications should validate inputs to return useful results and avoid overly broad queries.

Practical rules:

- Trim leading and trailing whitespace if the UI does not treat it as part of the search content.
- Enforce a minimum length for `Containing` searches, especially on large datasets.
- Handle empty strings before calling the repository; an empty search string can match a vast number of values and yield unintended results.
- Define how `null` is handled. Missing properties or null values are not empty strings; Cypher comparisons against null never evaluate to true.
- Limit result counts or use pagination when supported by the API and query, avoiding returning the entire graph just because a search term is too short.

Example service validating input:

```java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class PersonSearchService {

    private final PersonRepository people;

    public PersonSearchService(PersonRepository people) {
        this.people = people;
    }

    public List<Person> searchByName(String input) {
        if (input == null || input.isBlank()) {
            return List.of();
        }

        String fragment = input.trim();
        if (fragment.length() < 2) {
            return List.of();
        }

        return people.findByNameContainingIgnoreCase(fragment);
    }
}
```

This example chooses a two-character minimum rule for the person search use case. That is an application decision, not a mandatory SDN limit.

## 9. Substring matching vs. full-text search

`Containing`, `StartingWith`, and `EndingWith` are simple string predicates. They fit cases where you want to match an exact character sequence in a single property. They do not provide relevance ranking, fuzzy matching, synonym handling, or language analysis.

If your application needs multi-field search, tokenization, stemming, fuzzy matching, or ranking, consider Neo4j's full-text indexes and querying via the corresponding search procedures. In that case, `Neo4jClient` or `@Query` may be more suitable than standard derived queries.

On performance:

- Prefix conditions (`STARTS WITH`) can leverage range indexes in cases supported by Neo4j; inspect the execution plan.
- Substring (`CONTAINS`) and suffix (`ENDS WITH`) conditions generally do not have the same optimization characteristics as prefix searches on range indexes.
- For broad text search requirements, a full-text index is usually worth evaluating.
- Use `EXPLAIN` or `PROFILE` to check whether the actual query uses an index or scans many nodes.

Do not infer performance solely from the method name. Measure on data whose size and distribution resemble production.

## 10. When should you use `@Query` instead of a derived query?

Derived queries work well when conditions can be expressed with property names and built-in keywords. Switch to `@Query` or `Neo4jClient` when you need to:

- Combine multiple complex condition branches or custom Cypher expressions.
- Normalize diacritics or process text according to custom business rules.
- Search across multiple nodes or relationships in a single query.
- Use full-text indexes, result ranking, or Neo4j search procedures.
- Return an aggregated DTO instead of the `Person` entity.

Example manual query for case-insensitive prefix matching:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (p:Person)
    WHERE toLower(p.name) STARTS WITH toLower($prefix)
    RETURN p
    ORDER BY p.name
    """)
List<Person> searchByNormalizedPrefix(@Param("prefix") String prefix);
```

In this example, Cypher is written explicitly because the use case needs clear normalization and sorting. The parameter is still bound via `$prefix`.

## 11. Common mistakes

| Mistake | Cause | How to handle |
|---|---|---|
| Using `Containing` while expecting prefix-only matches | Confusing substring match with prefix match | Use `StartingWith` |
| Using `EndingWith` and getting empty results | Search text is not at the end of the property | Check data and use the right suffix |
| Different results between `An` and `an` | Default matching is case-sensitive | Add `IgnoreCase` where appropriate |
| Expecting `IgnoreCase` to ignore Vietnamese accents | `IgnoreCase` is not accent-insensitive search | Normalize accents separately or use a dedicated search solution |
| Empty string returns too many results | `Containing` with empty input can be overly broad | Validate input before calling the repository |
| Slow search on a large graph | Contains/suffix conditions may not leverage range indexes like prefixes | Use `PROFILE`, evaluate full-text indexes, or adjust the query |
| Method name uses the Neo4j property key instead of Java name | Confusing mapping metadata with model field names | Use Java property names in derived queries |

## 12. Self-check

1. How does `Containing` differ from `StartingWith` and `EndingWith` in where the search text can appear?
2. With `findByNameContainingIgnoreCase("AN")`, how does the search condition change compared to `findByNameContaining("AN")`?
3. Does `IgnoreCase` make `a` and `á` match as identical?
4. If the Java property `fullName` is mapped via `@Property("full_name")`, which name must the derived query use?
5. Why should you enforce a minimum input length for `Containing` searches?
6. When should you consider a full-text index instead of a derived query?

Choosing `Containing`, `StartingWith`, `EndingWith`, and `IgnoreCase` appropriately helps repositories express string search intent accurately. When requirements go beyond basic string matching, switch to explicit Cypher or full-text search to keep search rules and performance under clear control.
