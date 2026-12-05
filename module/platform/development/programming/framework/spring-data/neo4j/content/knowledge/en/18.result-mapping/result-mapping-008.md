# Column Aliases, Aggregated Results, and Scalar Values

A Cypher query can return whole nodes, relationships, individual properties, or values computed using aggregate functions. When using Spring Data Neo4j, the result must be mapped accurately to the Java type declared by the repository. If column names do not match the projection, numeric types are incompatible, or the query returns an unexpected row count, the application may receive `null`, conversion errors, or business-incorrect results.

This lesson explains how to define aliases with `AS`, map multi-column results into projections, return scalar values such as `Long` and `Double`, and handle aggregate functions like `count`, `sum`, `avg`, and `collect`.

## 1. RETURN Can Output Multiple Data Shapes

In Cypher, `RETURN` defines the columns of the result. For example:

```cypher
MATCH (p:Person)
RETURN p
```

The query returns `Person` nodes. If you only need a few properties:

```cypher
MATCH (p:Person)
RETURN p.personId, p.name
```

The result now has two columns, each named after its corresponding expression. To take explicit control of column names, use aliases:

```cypher
MATCH (p:Person)
RETURN p.personId AS personId,
       p.name AS displayName
```

The alias is the name the result-mapping layer can rely on. When returning a projection or DTO, give explicit, meaningful aliases instead of relying on Neo4j's default generated expression names.

## 2. Aliasing Columns with AS

`AS` assigns a name to an expression in `RETURN` or `WITH`:

```cypher
MATCH (p:Person)
RETURN p.name AS personName,
       p.age AS personAge
```

Here, the result has two columns: `personName` and `personAge`. If an interface projection declares `getPersonName()` and `getPersonAge()`, the alias names correspond to the properties Spring Data uses for mapping.

A few rules to follow:

- Use camelCase aliases matching Java getter/property names.
- Give each column a clear, unique alias.
- Never reuse the same alias for two different expressions in the same result.
- When renaming an alias in Cypher, update the corresponding projection, DTO, or `Record`-reading code.
- For aggregate queries, alias the aggregate expression as well so result-reading code stays readable.

For example, instead of returning an obscure expression:

```cypher
MATCH (p:Person)
RETURN count(p)
```

give it a name:

```cypher
MATCH (p:Person)
RETURN count(p) AS peopleCount
```

## 3. Mapping Multiple Columns to an Interface Projection

When a query returns multiple scalar values, an interface projection is a concise way to define the result shape.

Suppose you need to display statistics for a department:

```java
public interface DepartmentSummary {
    String getDepartmentCode();
    Long getPeopleCount();
    Double getAverageAge();
}
```

Repository:

```java
public interface DepartmentRepository
        extends Neo4jRepository<Department, String> {

    @Query("""
        MATCH (d:Department {departmentCode: $code})
        OPTIONAL MATCH (p:Person)-[:BELONGS_TO]->(d)
        RETURN d.departmentCode AS departmentCode,
               count(p) AS peopleCount,
               avg(p.age) AS averageAge
        """)
    Optional<DepartmentSummary> summarize(
        @Param("code") String code
    );
}
```

The aliases in `RETURN` match the getters on the projection:

| Cypher Alias | Java Getter | Result Type |
|---|---|---|
| `departmentCode` | `getDepartmentCode()` | `String` |
| `peopleCount` | `getPeopleCount()` | `Long` |
| `averageAge` | `getAverageAge()` | Nullable `Double` |

`OPTIONAL MATCH` keeps the `Department` node even when no one belongs to that department yet. When the department exists with no people, `count(p)` returns `0`, while `avg(p.age)` can be `null` because there are no age values to average. Therefore, using the wrapper `Double` is better suited than the primitive `double` for a getter that may receive null.

If no department exists with the passed code, the query produces no result rows and `Optional<DepartmentSummary>` is empty. This differs from a row with `peopleCount = 0` and `averageAge = null`.

## 4. Returning a Single Scalar Value

A scalar is a single value such as a count, sum, average, name, or status. If Cypher returns only one column, the repository can declare the corresponding Java type.

Example counting people by status:

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)
        WHERE p.status = $status
        RETURN count(p) AS total
        """)
    Long countByStatusValue(@Param("status") String status);
}
```

`count(p)` returns a 64-bit integer, so `Long` is the appropriate Java type. Even when no nodes match, an aggregate query without a grouping key still returns one row with the value `0`.

Example fetching a list of scalars instead of entities:

```java
@Query("""
    MATCH (p:Person)
    WHERE p.active = true
    RETURN p.name AS name
    ORDER BY name
    """)
List<String> findActiveNames();
```

Each row returns a string, so the result maps to `List<String>`. If the query produces no rows, an empty list is returned.

For a value that may not exist, you can declare `Optional<T>` if the query returns at most one row:

```java
@Query("""
    MATCH (p:Person {personId: $personId})
    RETURN p.name AS name
    """)
Optional<String> findName(@Param("personId") String personId);
```

Do not declare a single scalar return type for a query that can return multiple rows. If each node produces one value, use `List<T>` or constrain the query to guarantee at most one row according to business rules.

## 5. Common Aggregate Functions

Cypher provides aggregate functions for computing across multiple result rows.

| Function | Meaning | Typical Java Type Example |
|---|---|---|
| `count(expr)` | Counts non-null values | `Long` |
| `sum(expr)` | Sums numeric values | `Long` or `Double`, depending on input type |
| `avg(expr)` | Computes arithmetic mean | `Double` |
| `min(expr)` | Minimum value | Type corresponding to the expression |
| `max(expr)` | Maximum value | Type corresponding to the expression |
| `collect(expr)` | Gathers values into a list | `List<T>` |

Example computing sum and average age:

```cypher
MATCH (p:Person)
WHERE p.age IS NOT NULL
RETURN count(p) AS peopleCount,
       sum(p.age) AS totalAge,
       avg(p.age) AS averageAge,
       min(p.age) AS youngestAge,
       max(p.age) AS oldestAge
```

The result is one row containing five aggregated values. When age properties are stored as integers, `count` and `sum` typically map to `Long`, while `avg` maps to `Double`. Declare appropriate projection types and check the actual stored types in the database.

### count(*) and count(expression)

`count(*)` counts input rows. `count(expression)` counts only rows where the expression is not `null`.

This distinction is critical when using `OPTIONAL MATCH`:

```cypher
MATCH (d:Department {departmentCode: $code})
OPTIONAL MATCH (p:Person)-[:BELONGS_TO]->(d)
RETURN count(*) AS rowCount,
       count(p) AS peopleCount
```

If the department exists without people, `OPTIONAL MATCH` still keeps one row with `p = null`. In that case `count(*)` is `1`, whereas `count(p)` is `0`. If you want to count the actual person nodes found, use `count(p)`.

### collect() and Removing Duplicates

`collect(expr)` gathers non-null values into a list:

```cypher
MATCH (d:Department {departmentCode: $code})
OPTIONAL MATCH (p:Person)-[:BELONGS_TO]->(d)
RETURN collect(p.name) AS peopleNames
```

If there are no people, the resulting list is empty because `collect` skips `null`. If deduplication is needed:

```cypher
MATCH (p:Person)-[:BELONGS_TO]->(d:Department)
RETURN d.departmentCode AS departmentCode,
       collect(DISTINCT p.name) AS uniqueNames
```

Only use `DISTINCT` when business requirements call for unique values. It can increase processing cost and alter semantics if duplicate entries actually represent distinct events.

## 6. GROUP BY in Cypher via Non-Aggregating Expressions

Cypher does not have a separate `GROUP BY` clause like SQL. Any expressions in `RETURN` or `WITH` that are outside aggregate functions automatically act as grouping keys.

Example counting people by status:

```cypher
MATCH (p:Person)
RETURN p.status AS status,
       count(p) AS peopleCount
ORDER BY peopleCount DESC
```

`p.status` is a non-aggregating expression, so each distinct status value forms a group. `count(p)` counts the people in that group.

You can group across multiple dimensions:

```cypher
MATCH (p:Person)-[:BELONGS_TO]->(d:Department)
RETURN d.departmentCode AS departmentCode,
       p.status AS status,
       count(p) AS peopleCount
ORDER BY departmentCode, status
```

Each `(departmentCode, status)` pair forms a separate group. If one person can have multiple matching relationships, clarify whether you are counting paths or distinct people. Use `count(DISTINCT p)` when you want to count each person node once per group.

## 7. Using WITH to Stage Aggregations

`WITH` passes intermediate results to the next stage of the query. It can filter after aggregation, rename expressions, and restrict which variables remain in scope.

For example, finding only departments with at least 10 people:

```cypher
MATCH (p:Person)-[:BELONGS_TO]->(d:Department)
WITH d, count(DISTINCT p) AS peopleCount
WHERE peopleCount >= $minimumPeople
RETURN d.departmentCode AS departmentCode,
       d.name AS departmentName,
       peopleCount
ORDER BY peopleCount DESC
```

Here:

1. `MATCH` finds people and departments.
2. `WITH` groups by `d` and computes `peopleCount`.
3. `WHERE` filters the aggregated results after counting people.
4. `RETURN` outputs the fields to display.

After `WITH`, only variables carried forward in `WITH` remain in scope. Therefore, if later clauses need `d`, keep `d` in the `WITH` list; if you only pass `peopleCount`, `d` will no longer be accessible.

## 8. Mapping Aggregated Results into a Projection

A projection packages an aggregated result row into a clearly named Java type:

```java
public interface DepartmentStatusCount {
    String getDepartmentCode();
    String getStatus();
    Long getPeopleCount();
}
```

```java
@Query("""
    MATCH (p:Person)-[:BELONGS_TO]->(d:Department)
    RETURN d.departmentCode AS departmentCode,
           p.status AS status,
           count(DISTINCT p) AS peopleCount
    ORDER BY departmentCode, status
    """)
List<DepartmentStatusCount> countPeopleByDepartmentAndStatus();
```

Each row in the result corresponds to a department and status combination. The aliases `departmentCode`, `status`, and `peopleCount` must match the getters on the interface. `Long` is used for counts to avoid `Integer` overflow as data grows.

If you need a DTO class instead of an interface projection, you can use constructor mapping supported by Spring Data Neo4j depending on the result shape and library version. Verify constructor parameter order, column names, and actual data types. When custom mapping is complex, `Neo4jClient` lets you read each `Record` and convert explicitly.

## 9. Manual Mapping with Neo4jClient

`Neo4jClient` is well suited when you want control over converting each Cypher column into a DTO. Example:

```java
public record DepartmentStatsRow(
    String departmentCode,
    long peopleCount,
    Double averageAge
) {}
```

```java
Optional<DepartmentStatsRow> result = neo4jClient.query("""
    MATCH (d:Department {departmentCode: $code})
    OPTIONAL MATCH (p:Person)-[:BELONGS_TO]->(d)
    RETURN d.departmentCode AS departmentCode,
           count(p) AS peopleCount,
           avg(p.age) AS averageAge
    """)
    .bind(code).to("code")
    .fetchAs(DepartmentStatsRow.class)
    .mappedBy((typeSystem, record) -> new DepartmentStatsRow(
        record.get("departmentCode").asString(),
        record.get("peopleCount").asLong(),
        record.get("averageAge").isNull()
            ? null
            : record.get("averageAge").asDouble()
    ))
    .one();
```

The mapper reads values by their defined aliases. For `averageAge`, it checks `isNull()` before calling `asDouble()` because `avg()` can yield no value when no valid ages exist. Calling `.one()` expresses an expectation of at most one row and returns an `Optional`; if the query returns multiple rows, the API throws an error rather than silently picking one.

If you need multiple rows, use `.all()` and map into a collection. If you only need simple maps, `fetch().all()` can return a list of maps keyed by column name; explicit mapping with `mappedBy` usually gives better type safety and null handling.

## 10. Distinguishing No Rows from Null Values

The following two situations are not the same:

**No result rows:** `MATCH` fails to find a node or pattern. The repository returns an empty collection or `Optional.empty()` depending on the return type.

**Row exists, but a column is null:** the root node exists, yet a property is absent, or an aggregate function had no values to compute. A projection can still be created, with the corresponding field set to null.

Example:

```cypher
MATCH (d:Department {departmentCode: $code})
OPTIONAL MATCH (p:Person)-[:BELONGS_TO]->(d)
RETURN d.name AS departmentName,
       count(p) AS peopleCount,
       avg(p.age) AS averageAge
```

- If the department does not exist, there are no rows.
- If the department exists with no people, `peopleCount = 0` and `averageAge = null`.
- If there are people, all with null `age`, `peopleCount` is greater than 0, yet `averageAge = null`.
- If there are people with valid ages, `averageAge` is a floating-point number.

Choose `Optional`, collections, wrapper types, and defaulting rules to match these cases accurately. Do not replace null with `0` if business logic must distinguish "no data" from "a value of 0".

## 11. Common Mapping Mistakes

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Projection returns null for a field | Alias does not match getter/property name | Set the alias to match the property name expected by the projection. |
| Numeric conversion error | Declaring `Integer` while aggregated value is a 64-bit integer or `Double` | Use `Long` for counts and a numeric type matching the expression. |
| Scalar repository receives no valid mapping | Query returns multiple columns or rows while Java type holds a single value | Return only one column and guarantee cardinality, or use `List`/projection. |
| Empty `Optional` even though count 0 was expected | Query has a grouping key and forms no groups | Use an ungrouped aggregate query or `OPTIONAL MATCH` from an appropriate root node. |
| `count(*)` exceeds actual node count | `OPTIONAL MATCH` keeps a row with null variables, or multiple relationships multiply rows | Use `count(node)` or `count(DISTINCT node)` as appropriate. |
| `avg()` fails when there is no data | Mapping null into a primitive | Use `Double` or handle null explicitly. |
| `collect` list has duplicate items | Multiple paths produce the same value | Use `collect(DISTINCT expression)` when deduplication is needed. |

## 12. Result Mapping Design Process

1. Decide whether the output should be an entity, a single scalar, a list of scalars, or multiple columns.
2. Write `RETURN` with only the required expressions.
3. Choose stable camelCase aliases matching your projection/DTO.
4. Pick Java types based on actual Cypher types: `Long` for count, `Double` for avg, and wrapper types for nullable values.
5. Check cardinality: zero rows, one row, or multiple rows.
6. For aggregations, identify grouping keys and the difference between `count(*)`, `count(node)`, and `count(DISTINCT node)`.
7. Test with empty datasets, null properties, missing groups, and multiple duplicate-path relationships.
8. Use `Neo4jClient` when you need custom mapping or row-level null/type handling.

## 13. Key Takeaways

Aliasing with `AS` is the contract between Cypher and the Java class receiving the result. For interface projections, aliases must match properties/getters; for scalars, the query must return a single column of a compatible Java type; for scalar lists, each row produces one element in the collection.

Aggregate functions must be understood in terms of cardinality and nulls: `count(expr)` ignores nulls, `count(*)` counts rows, `collect()` skips nulls, and `avg()` can return null when no numeric values exist. Non-aggregating expressions form grouping keys, and `WITH` breaks a query into stages. Once you understand result row shapes, aliases, types, and row counts, result mapping in Spring Data Neo4j becomes predictable and far less error-prone.
