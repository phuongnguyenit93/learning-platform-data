# No Results, Multiple Results, or Record Missing Data to Map

When a Spring Data Neo4j (SDN) query does not return the expected data, distinguish three scenarios: Cypher produced zero records, Cypher produced multiple records while Java accepts only one result, or a record exists but is missing columns or values needed for the mapper to build an object. These three scenarios have different root causes and fixes.

A common mistake is seeing `null` and concluding the query found no node. In Neo4j, a record can exist while a property or part of an `OPTIONAL MATCH` is `null`. Conversely, a query can return multiple rows because a node connects to multiple relationships, even though the application only wants one object. To diagnose accurately, inspect record count, returned column names, data types, and nullability before changing repositories or DTOs.

## 1. Distinguishing Cardinality from Data Inside a Record

Cypher results form a stream of records. Each record has a set of columns (keys) and corresponding values. Zero records, one record containing `null`, and multiple records are three distinct states:

| Scenario | Example | Meaning |
|---|---|---|
| No records | `MATCH (p:Person {personId: $id}) RETURN p` finds no Person | No data rows reach `RETURN` |
| Record exists, column is null | Person exists without `email`; or `OPTIONAL MATCH` finds no Company | Record still exists, one field has value `null` |
| Multiple records | A Person has three `WORKS_AT` relationships or the query matches three paths | One query produces three result rows |
| Record exists, missing column | Query returns `p.name AS fullName` while mapper reads `name` | Contract between Cypher and mapper mismatches |
| Column exists, wrong type | `RETURN p.age AS age` returns a number but mapper calls `asString()` | Column exists but cannot convert to the requested Java type |

Before debugging Java code, run the exact Cypher query with the same parameters in Neo4j Browser or a query tool to confirm row count and column names. Do not merely check whether the node exists using a different query, because the application query may have extra `MATCH`, `WHERE`, relationship patterns, or `WITH` clauses that alter cardinality.

## 2. Why Can MATCH Return Zero Records?

Cypher clauses pass intermediate rows from one clause to the next. If a required `MATCH` finds no matching pattern, it passes zero rows to the next clause. Consequently, the trailing `RETURN` does not execute against any input rows.

Example:

```cypher
MATCH (p:Person {personId: $personId})
MATCH (p)-[:WORKS_AT]->(c:Company)
RETURN p.personId AS personId,
       c.name AS companyName;
```

The query only returns rows when both the Person and a `WORKS_AT` relationship with a Company exist. If the Person exists but has no company yet, the result is still zero records.

Check step by step by temporarily simplifying the pattern:

```cypher
MATCH (p:Person {personId: $personId})
RETURN p.personId AS personId,
       p.name AS name;
```

If this query returns a row, incrementally add relationship patterns to pinpoint which clause eliminates the data. You can use `count(*)` to check row counts after each stage of the query.

### Using OPTIONAL MATCH When a Relationship Is Optional

If the Person should still appear even without a Company, use `OPTIONAL MATCH`:

```cypher
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[:WORKS_AT]->(c:Company)
RETURN p.personId AS personId,
       p.name AS name,
       c.name AS companyName;
```

When the Person exists without a Company, the query returns one record; `personId` and `name` have values, and `companyName` is `null`. When the Person does not exist, the query still returns zero records because the first `MATCH` is mandatory.

`OPTIONAL MATCH` is analogous to an outer join: unmatched pattern parts are represented as `null`, allowing rows from the mandatory part to flow through the pipeline.

### Placing WHERE Properly with OPTIONAL MATCH

A `WHERE` clause placed immediately after `OPTIONAL MATCH` belongs to the optional pattern's filter:

```cypher
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[:WORKS_AT]->(c:Company)
WHERE c.active = true
RETURN p.personId AS personId,
       c.name AS companyName;
```

If there is no active Company, the Person is still returned with `companyName = null`. Moving the condition to a subsequent `WITH` can filter out the null row:

```cypher
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[:WORKS_AT]->(c:Company)
WITH p, c
WHERE c.active = true
RETURN p.personId AS personId,
       c.name AS companyName;
```

In the second query, `c.active = true` does not evaluate to true when `c` is null; the row is dropped and the result becomes zero records. When diagnosing an unexpected empty result, also check the placement of `WHERE`.

## 3. Distinguishing Zero Records from Null Properties

Neo4j allows nodes and relationships to lack the same set of properties. Returning a non-existent property yields `null` in the record:

```cypher
MATCH (p:Person {personId: $personId})
RETURN p.personId AS personId,
       p.email AS email;
```

If the Person exists without an `email` property, the query still returns one record with `email` as `null`. A missing property does not drop the entire record.

In Cypher, `null` represents a missing or unknown value. Use `IS NULL` and `IS NOT NULL` for checks; do not use `= null` or `<> null` because those comparisons yield `null` rather than the expected boolean:

```cypher
MATCH (p:Person)
WHERE p.email IS NULL
RETURN p.personId AS personId;
```

You can use `coalesce()` to supply a default value:

```cypher
MATCH (p:Person {personId: $personId})
RETURN p.personId AS personId,
       coalesce(p.email, 'NOT_UPDATED') AS email;
```

Use a fallback only when business logic accepts replacing a missing value. If you must distinguish an unset email from an email literally set to a default string, return an additional flag or preserve `null` in the result.

Note: Neo4j does not store properties with null values. Setting a property to `null` via `SET` deletes that property. Therefore, a non-existent property and a null property appear identically when read from the graph.

## 4. Why Can One Node Produce Multiple Records?

One node can match multiple relationships or multiple paths. Each matching pattern combination can generate a result row.

Example:

```cypher
MATCH (p:Person {personId: $personId})-[:KNOWS]->(friend:Person)
RETURN p.personId AS personId,
       friend.personId AS friendId;
```

If a Person has four friends, the query returns four records. If a repository method declares return type `Optional<Person>` or `Person`, but a custom query returns multiple records, SDN throws `IncorrectResultSizeDataAccessException` because the Java contract allows at most one result.

This is not necessarily duplicate data. It may be the valid graph cardinality mismatched with the method's return type.

### Using DISTINCT When You Genuinely Want to Deduplicate Records

If multiple paths bring the same node into results and the application only needs distinct nodes:

```cypher
MATCH (p:Person {personId: $personId})-[:KNOWS]->(friend:Person)
RETURN DISTINCT friend.personId AS friendId,
                friend.name AS friendName
ORDER BY friendId;
```

`DISTINCT` applies to the entire set of expressions in `RETURN`. If two records share `friendId` but have different `friendName` values, they remain two distinct records. Select the exact columns needed for uniqueness.

If you need one unique Person without relationship details, you can return the root node:

```cypher
MATCH (p:Person {personId: $personId})-[:KNOWS]->(friend:Person)
RETURN DISTINCT friend;
```

### Collapsing Multiple Rows into One Record with collect

If the goal is one Person together with a list of friends, use aggregation:

```cypher
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[:KNOWS]->(friend:Person)
RETURN p.personId AS personId,
       p.name AS name,
       collect(DISTINCT friend.personId) AS friendIds,
       count(DISTINCT friend) AS friendCount;
```

When the Person exists with no friends, aggregation still returns one record: `friendIds` is an empty list and `friendCount` is 0. If the Person does not exist, the mandatory `MATCH` still returns zero records.

Do not use `first()` or `LIMIT 1` to hide multiple results when the business requirement genuinely needs all friends. Pick one of three approaches based on requirements: return a collection, intentionally deduplicate, or aggregate into one record.

## 5. Multiple MATCH Clauses Can Multiply Row Counts Unexpectedly

When a Person has many friends and many interests, two independent patterns can create a Cartesian product between matches. Example:

```cypher
MATCH (p:Person {personId: $personId})-[:KNOWS]->(friend:Person)
MATCH (p)-[:LIKES]->(topic:Topic)
RETURN p.personId AS personId,
       count(friend) AS friendCount,
       count(topic) AS topicCount;
```

With 3 friends and 4 topics, the intermediate stream contains 12 rows. Both `count(friend)` and `count(topic)` can return 12 instead of 3 and 4.

For simple queries, use `count(DISTINCT ...)`:

```cypher
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[:KNOWS]->(friend:Person)
OPTIONAL MATCH (p)-[:LIKES]->(topic:Topic)
RETURN p.personId AS personId,
       count(DISTINCT friend) AS friendCount,
       count(DISTINCT topic) AS topicCount;
```

When each branch has complex logic, use subqueries to compute each metric separately and combine them:

```cypher
MATCH (p:Person {personId: $personId})
CALL {
    WITH p
    OPTIONAL MATCH (p)-[:KNOWS]->(friend:Person)
    RETURN count(DISTINCT friend) AS friendCount
}
CALL {
    WITH p
    OPTIONAL MATCH (p)-[:LIKES]->(topic:Topic)
    RETURN count(DISTINCT topic) AS topicCount
}
RETURN p.personId AS personId,
       friendCount,
       topicCount;
```

Both subqueries return one aggregated row per `p`, preventing row multiplication across branches. This is a clean approach when multiple independent aggregations from the same root node are needed.

## 6. Choosing Repository Return Types by Result Count

The repository return type is part of the cardinality contract. Pick the type based on how many results the query is allowed to return:

| Return type | Zero records | One record | Multiple records |
|---|---|---|---|
| `Person` or single DTO `T` | Returns `null` | Returns object | `IncorrectResultSizeDataAccessException` |
| `Optional<Person>` | `Optional.empty()` | `Optional.of(...)` | `IncorrectResultSizeDataAccessException` |
| `List<Person>` / `Collection<Person>` | Empty collection | Single-element collection | Collection containing all |
| Reactive `Mono<Person>` | `Mono.empty()` | Emits one object | `IncorrectResultSizeDataAccessException` |
| Reactive `Flux<Person>` | `Flux.empty()` | Emits one object | Emits multiple objects |

Repository example:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, Long> {

    Optional<Person> findByPersonId(String personId);

    List<Person> findAllByName(String name);
}
```

`findByPersonId` with return type `Optional<Person>` expresses an expectation of at most one person. If `personId` is a business key, protect it with a corresponding uniqueness constraint in the database. `findAllByName` explicitly signals that names may repeat and the method accepts multiple results.

With reactive repositories, choose `Mono<T>` for zero-or-one and `Flux<T>` for zero-to-many. Do not pick `Mono<T>` merely because the caller wants one object if the query can actually return many; fix the query or use `Flux`/collection.

## 7. Neo4jClient: one(), first(), and all()

`Neo4jClient` offers three ways to retrieve records after defining a mapping:

DTO used in the example:

```java
public record PersonNameView(String personId, String name) {
}
```

```java
var fetch = neo4jClient.query("""
        MATCH (p:Person {personId: $personId})
        RETURN p.personId AS personId,
               p.name AS name
        """)
        .bind(personId).to("personId")
        .fetchAs(PersonNameView.class)
        .mappedBy((typeSystem, record) -> new PersonNameView(
                record.get("personId").asString(),
                record.get("name").asString()));
```

Then choose how to read:

```java
Optional<PersonNameView> optional = fetch.one();
Optional<PersonNameView> first = fetch.first();
Collection<PersonNameView> all = fetch.all();
```

Each terminal method executes the fetch with its corresponding cardinality semantics; when testing all three in one test, each call executes the query to observe its own behavior.

- `one()` returns an `Optional` with exactly one record or empty if none; if more than one record exists, it throws an exception.
- `first()` takes only the first record; if none exist, it returns empty. If the query can return multiple rows, add `ORDER BY` to make ordering deterministic or `LIMIT 1` if business rules genuinely want one row.
- `all()` retrieves all records as a collection; suitable for zero-to-many cardinality when the result fits comfortably in memory.

`first()` is not a fix for cardinality bugs. If a query is supposed to match one person but returns many due to a missing uniqueness constraint or `WHERE` filter, taking the first record masks a data error. Use it only when selecting the first result is an explicit business rule.

With `ReactiveNeo4jClient`, the corresponding methods return `Mono<T>` for `one()`/`first()` and `Flux<T>` for `all()`:

```java
Mono<PersonNameView> one = reactiveNeo4jClient.query(CYPHER)
        .bind(personId).to("personId")
        .fetchAs(PersonNameView.class)
        .mappedBy((typeSystem, record) -> new PersonNameView(
                record.get("personId").asString(),
                record.get("name").asString()))
        .one();

Flux<PersonNameView> many = reactiveNeo4jClient.query(CYPHER)
        .bind(personId).to("personId")
        .fetchAs(PersonNameView.class)
        .mappedBy((typeSystem, record) -> new PersonNameView(
                record.get("personId").asString(),
                record.get("name").asString()))
        .all();
```

Reactive queries execute only when the publisher is subscribed to. Handle `Mono.empty()` with `switchIfEmpty(...)` when business logic requires a specific response for not-found cases.

## 8. Missing Column in a Record vs. Null Column Value

In custom mapping, the mapper receives a `Record` from the Neo4j Java Driver. Distinguish:

- Column missing from the record: Cypher alias is wrong or the query does not `RETURN` that field. `record.containsKey("name")` returns false; calling `record.get("name")` will not read the expected column.
- Column present in the record with a null value: key exists, `record.get("name").isNull()` returns true.
- Column has a value of the wrong type: key exists and is non-null, but `asString()`, `asLong()`, or a converter cannot convert that type.

Defensive mapper example:

```java
import org.neo4j.driver.Record;
import org.neo4j.driver.Value;

private static String requiredString(Record record, String key) {
    if (!record.containsKey(key)) {
        throw new IllegalStateException(
                "Cypher result is missing required column: " + key);
    }

    Value value = record.get(key);
    if (value.isNull()) {
        throw new IllegalStateException(
                "Required column is null: " + key);
    }

    return value.asString();
}

private static String nullableString(Record record, String key) {
    if (!record.containsKey(key)) {
        throw new IllegalStateException(
                "Cypher result is missing expected column: " + key);
    }

    return record.get(key).asString(null);
}
```

`requiredString` fails distinctly when a column is missing or null; if the value is not a string, the Driver throws a type conversion error. `nullableString` permits null column values while still treating a missing alias as a query contract violation.

Avoid returning `null` for every mapper failure. Doing so makes misspelled aliases, missing data, and type mismatches look identical, making root causes hard to trace.

## 9. Aliases in RETURN Are a Contract with the Mapper

Cypher lets you rename columns using `AS`. The mapper must read the exact alias name, including casing.

Query:

```cypher
MATCH (p:Person {personId: $personId})
RETURN p.personId AS personId,
       p.name AS displayName;
```

The mapper must read `displayName`:

```java
PersonNameView summary = new PersonNameView(
        record.get("personId").asString(),
        record.get("displayName").asString());
```

If the mapper still reads `name`, the record has no such key. The fix is to align the alias and the mapper; no graph data changes are needed.

Give every expression in a custom query an explicit alias:

```cypher
RETURN p.personId AS personId,
       p.name AS name,
       count(DISTINCT friend) AS friendCount;
```

Avoid relying on auto-generated expression names like `p.name`, `count(friend)`, or `properties(p)` in DTOs. Do not use `RETURN *` for stable API contracts because adding variables to the query can change the record shape.

## 10. Handling Mismatched Data Types

The Neo4j Java Driver wraps every value in `Value`. Mappers must read values according to the actual Cypher type:

| Cypher type | Common accessor |
|---|---|
| `STRING` | `asString()` |
| `INTEGER` | `asLong()` or `asInt()` if no precision loss |
| `FLOAT` | `asDouble()` |
| `BOOLEAN` | `asBoolean()` |
| `LIST` | `asList(...)` |
| `MAP` | `asMap(...)` or map fields individually |
| `DATE`, `LOCAL DATETIME`, `ZONED DATETIME` | Use the corresponding Driver and SDN converters/types |

For example, if `age` is stored as an integer:

```cypher
MATCH (p:Person {personId: $personId})
RETURN p.personId AS personId,
       p.age AS age;
```

Read it with:

```java
long age = record.get("age").asLong();
```

If the property may be absent, check for null first or use the default-value overload:

```java
long age = record.get("age").asLong(-1L);
```

Use `-1` only if it is an accepted business sentinel. If you must distinguish missing age from age 0, use a nullable `Long` instead of primitive `long`.

Do not convert every value via `toString()` to work around type errors. For instance, turning the number `42` into the string `"42"` breaks the API's type contract and hides data quality issues.

## 11. A Complete Query Handling Zero Results, Optional Fields, and Cardinality

Suppose an API needs to return a Person summary with `personId`, `name`, a list of company names, and friend count. A Person might have no company or no friends yet. The query must return exactly one record if the Person exists:

```cypher
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[:WORKS_AT]->(company:Company)
WITH p, collect(DISTINCT company.name) AS companyNames
OPTIONAL MATCH (p)-[:KNOWS]->(friend:Person)
RETURN p.personId AS personId,
       p.name AS name,
       companyNames AS companyNames,
       count(DISTINCT friend) AS friendCount;
```

DTO:

```java
import java.util.List;

public record PersonSummary(
        String personId,
        String name,
        List<String> companyNames,
        long friendCount) {
}
```

Illustrative mapper:

```java
import java.util.List;
import java.util.Optional;

import org.neo4j.driver.Record;
import org.neo4j.driver.Value;
import org.springframework.data.neo4j.core.Neo4jClient;

private static final String PERSON_SUMMARY_QUERY = """
        MATCH (p:Person {personId: $personId})
        OPTIONAL MATCH (p)-[:WORKS_AT]->(company:Company)
        WITH p, collect(DISTINCT company.name) AS companyNames
        OPTIONAL MATCH (p)-[:KNOWS]->(friend:Person)
        RETURN p.personId AS personId,
               p.name AS name,
               companyNames AS companyNames,
               count(DISTINCT friend) AS friendCount
        """;

public Optional<PersonSummary> findSummary(String personId) {
    return neo4jClient.query(PERSON_SUMMARY_QUERY)
            .bind(personId).to("personId")
            .fetchAs(PersonSummary.class)
            .mappedBy((typeSystem, record) -> {
                String id = requiredString(record, "personId");
                String name = requiredString(record, "name");
                Value companyNamesValue = record.get("companyNames");

                List<String> companyNames = companyNamesValue.isNull()
                        ? List.of()
                        : companyNamesValue.asList(Value::asString);

                long friendCount = record.get("friendCount").asLong();
                return new PersonSummary(id, name, companyNames, friendCount);
            })
            .one();
}
```

This method returns `Optional.empty()` if the Person does not exist. If the Person exists with no Companies or Friends, it still returns one DTO with an empty `companyNames` list and `friendCount = 0`. If the query accidentally produces multiple records for the same Person, `one()` fails rather than silently picking one row.

In production code, verify key presence for `companyNames` and `friendCount` before reading as shown in the previous section, or guarantee the query always returns those aliases. These are required columns of the DTO contract even though the collection may be empty.

## 12. Diagnosing in Order

When results are wrong, follow this sequence:

1. **Run the query directly:** Use the exact parameters bound by the application and count the records.
2. **Check mandatory patterns:** Identify which `MATCH` might drop all rows; replace with `OPTIONAL MATCH` if the pattern is truly optional.
3. **Check WHERE:** Confirm which `MATCH` owns the condition and whether it unexpectedly filters out null rows.
4. **Check fan-out:** Count matching relationships/paths; check whether multiple rows stem from multiple edges or multiple `MATCH` branches.
5. **Check aliases:** Compare `RETURN ... AS ...` with `record.keys()` or `record.containsKey(...)`.
6. **Check nulls:** Use `IS NULL` and `IS NOT NULL` in Cypher and `Value.isNull()` in Java.
7. **Check types:** Match Cypher types with `asString()`, `asLong()`, `asDouble()`, or converters.
8. **Check return types:** `Optional`/`Mono` for zero-or-one; `List`/`Flux` for zero-to-many.
9. **Check uniqueness:** If business rules require a single node, verify the key has a uniqueness constraint and the query uses that key.
10. **Write integration tests:** Cover zero, one, many, optional nulls, and alias/type mismatches to prevent regressions.

Do not patch by adding `LIMIT 1` before determining whether multiple records are valid or anomalous. If the data is wrong, fix constraints or query logic. If multiple records are valid, change the return type or aggregate the data.

## 13. Testing Edge Cases

Integration tests should have fixtures for at least these cases:

| Fixture | Expected result |
|---|---|
| No Person for ID | `Optional.empty()` or `Mono.empty()` |
| Person exists, no Company | One record, empty `companyNames` |
| Person exists, multiple Friends | One summary with accurate `friendCount` or multiple records if query returns one row per Friend |
| Query returns same root via multiple relationships | `DISTINCT` or aggregation yielding the designed cardinality |
| Required alias missing | Mapping test fails clearly with the missing column name |
| Optional property missing | Record exists, field nullable/default per contract |
| Property has wrong type | Mapping fails instead of silently stringifying |

Example repository cardinality test:

```java
@Test
void returnsEmptyWhenPersonDoesNotExist() {
    assertThat(personRepository.findByPersonId("missing-id"))
            .isEmpty();
}

@Test
void returnsAllPeopleWhenNameIsNotUnique() {
    List<Person> people = personRepository.findAllByName("Alex");

    assertThat(people).hasSize(2);
}
```

Example `Neo4jClient` test detecting multiple records:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.dao.IncorrectResultSizeDataAccessException;

@Test
void oneFailsWhenQueryReturnsMoreThanOneRecord() {
    assertThatThrownBy(() -> neo4jClient.query("""
            UNWIND [1, 2] AS value
            RETURN value AS value
            """)
            .fetchAs(Long.class)
            .mappedBy((typeSystem, record) -> record.get("value").asLong())
            .one())
            .isInstanceOf(IncorrectResultSizeDataAccessException.class);
}
```

This example verifies the cardinality of `Neo4jClient.one()`. When writing tests for a specific SDN version, confirm exception translation by the Spring layer being called; if testing a raw Driver API directly, the exception type may differ.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `MATCH` for an optional relationship | Person disappears when relationship is absent | Use `OPTIONAL MATCH` |
| Placing `WHERE` after `WITH` filtering null rows | Query unexpectedly returns zero records | Place condition in the proper `OPTIONAL MATCH` or handle null explicitly |
| Using `Optional<T>` for a multi-row query | `IncorrectResultSizeDataAccessException` | Return `List<T>`/`Flux<T>` or aggregate results |
| Using `first()` to hide multiple records | Picks an arbitrary result, masks cardinality bug | Define rule, add `ORDER BY`/`LIMIT`, or fix query |
| Not separating zero records from null fields | Incorrect business handling | Check `Optional`/`Mono` and `Value.isNull()` separately |
| Mapper reads a non-existent alias | Record read or mapping error | Sync `RETURN AS` with mapper keys |
| Mapper calls `asString()` on a number | Type conversion failure | Use the right typed accessor or fix Cypher projection |
| Using `coalesce()` on every null field | Masks missing data state | Apply fallback only when explicitly defined by business rules |
| Two MATCH branches multiply row counts | Inflated counts and duplicate records | Use `count(DISTINCT ...)` or separate subqueries |
| Query uses `RETURN *` | Result contract breaks when query expands | List aliases explicitly |
| Testing only the happy path with all relationships present | Misses optional patterns or null properties | Test zero, many, and missing-property fixtures |

## 15. Practice Exercises

Build a Person summary API:

1. Create `Person` with a unique `personId` and a `name` property.
2. Create one Person with no Company, one Person with one Company, and one Person with two Companies.
3. Write a query with mandatory `MATCH` for Person and `OPTIONAL MATCH` for Company.
4. Return `companyNames` via `collect(DISTINCT ...)` so each Person produces only one record.
5. Add `KNOWS` and check `count(DISTINCT friend)` when a Person has no friends and when they have multiple friends.
6. Write a repository method returning `Optional<Person>` and intentionally run a query producing multiple records to observe the exception.
7. Write another method returning `List<Person>` or `Flux<Person>` for zero-to-many queries.
8. Use `Neo4jClient.one()`, `first()`, and `all()` against queries with zero, one, and many records.
9. Rename alias `name` to `displayName` while keeping the old mapper; observe the error and then fix the contract.
10. Delete an optional property in a fixture and verify the mapper handles null properly.
11. Try returning `p.age` as a number and reading it with `asString()` to observe the type mismatch.
12. Write integration tests for each cardinality and missing-data case.

After completing the exercises, you should be able to explain the difference between zero records and a record with null, why multiple relationships produce multiple rows, when to use `OPTIONAL MATCH`, how to select return types, and how to validate aliases/types in a mapper.

## Conclusion

Empty results, multiple results, and records missing data are three distinct problems. `MATCH` can drop all rows; `OPTIONAL MATCH` preserves rows with missing parts represented as null. A node with multiple relationships can yield multiple records; use collections, `DISTINCT`, or aggregation according to your goal. Pick `Optional`/`Mono` for zero-or-one and `List`/`Flux` for zero-to-many. With `Neo4jClient`, `one()`, `first()`, and `all()` have distinct semantics. In mappers, check keys, nulls, and data types separately; aliases in `RETURN` must match the keys read by Java. Integration tests should cover zero, one, many, and optional properties so issues are caught before production.

## References

- [Spring Data Neo4j – Repository Query Return Types](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-return-types-reference.html)
- [Spring Data Neo4j – Neo4jClient.RunnableSpec API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jClient.RunnableSpec.html)
- [Spring Data Neo4j – Neo4jClient.RecordFetchSpec API](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/org/springframework/data/neo4j/core/Neo4jClient.RecordFetchSpec.html)
- [Neo4j Cypher Manual – OPTIONAL MATCH](https://neo4j.com/docs/cypher-manual/current/clauses/optional-match/)
- [Neo4j Cypher Manual – RETURN](https://neo4j.com/docs/cypher-manual/current/clauses/return/)
- [Neo4j Cypher Manual – Working with null](https://neo4j.com/docs/cypher-manual/current/values-and-types/working-with-null/)
- [Neo4j Java Driver – Value API](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Value.html)
