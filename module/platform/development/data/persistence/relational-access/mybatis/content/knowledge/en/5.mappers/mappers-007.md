# Returning Results as a Map and the Role of @MapKey

## 1. Objectives and Scope

In the **Mapper** chapter of the **MYBATIS** module, the `Map` type can express two very different needs: holding the columns of a single row or creating a lookup table for multiple objects. Distinguishing these two needs is essential to choosing the right method signature, result configuration, and `@MapKey` annotation.

MyBatis allows writing SQL proactively, mapping parameters, and receiving Java results in the desired structure. `Map` is one option for that structure; it does not replace specifying result shape, data types, and key uniqueness.

After this lesson, you will be able to:

- Distinguish `Map<String, Object>`, `List<Map<String, Object>>`, and `Map<Long, UserSummary>`.
- Explain accurately where `@MapKey` extracts its key from.
- Combine `@MapKey` with DTO results or per-row Map results.
- Predict behavior when there is no data, duplicate keys, or NULL keys.
- Recognize limitations regarding ordering, JDBC types, and one-to-many grouping.

The examples use MyBatis 3 and assume DataSource, JDBC driver, schema, and Mappers are appropriately configured before invocation.

## 2. Two Structural Levels to Distinguish

### 2.1. A Map Representing One Row

An SQL row:

```text
id | display_name | email
10 | An Nguyễn    | an@example.com
```

can become:

```text
{
  "id": 10,
  "displayName": "An Nguyễn",
  "email": "an@example.com"
}
```

This Map holds the data of **one record**. Keys are the names chosen by the mapping, and values are the values of each mapped column or property.

Common signature:

```java
Map<String, Object> findRawById(@Param("id") Long id);
```

`@MapKey` is not needed merely to represent a single row as a Map.

### 2.2. A Map Serving as a Lookup Table for Multiple Results

For multiple users, you might want:

```text
{
  10: UserSummary(id=10, displayName="An Nguyễn"),
  20: UserSummary(id=20, displayName="Bình Trần")
}
```

This Map has one entry per lookup key. Each value is a complete result object, not a single column.

Corresponding signature:

```java
@MapKey("id")
Map<Long, UserSummary> indexByStatus(@Param("status") String status);
```

`@MapKey("id")` instructs MyBatis to read the `id` property from each mapped `UserSummary` object to use as the key in the outer Map.

### 2.3. Comparison Table

| Java Contract | Meaning | Is @MapKey Needed for This Use Case? |
| --- | --- | --- |
| `Map<String, Object>` | One row of named values | No |
| `List<Map<String, Object>>` | Multiple rows, each row is a Map | No |
| `List<UserSummary>` | Multiple rows/objects per mapping | No |
| `Map<Long, UserSummary>` | Multiple objects indexed by ID | Yes, in standard Mapper declarations |
| `Map<Long, Map<String, Object>>` | Multiple row Maps indexed by ID | Yes, in standard Mapper declarations |

Do not add the annotation just because you see the word `Map`. First determine whether you are describing one row or indexing an entire result set.

## 3. @MapKey Operates After Per-Result Mapping

For a Map method with `@MapKey`, the conceptual flow is:

```text
SQL returns rows
    -> Map into result objects
    -> Read the property specified by @MapKey
    -> Put each object into the outer Map under that key
```

You can picture it with roughly equivalent Java code:

```java
Map<Long, UserSummary> index = new HashMap<>();
for (UserSummary user : users) {
    index.put(user.getId(), user);
}
```

This is an explanatory model, not code you need to write yourself for the annotation to work. On the corresponding execution path, the Mapper uses capabilities such as `SqlSession.selectMap` to construct the indexed structure.

The crucial point is that `@MapKey` selects **a property of the mapped Java result**, not directly an arbitrary column name in SQL.

If SQL has:

```sql
SELECT user_id FROM legacy_user
```

and the resultMap maps `user_id` to the Java property `id`, the annotation is normally:

```java
@MapKey("id")
```

not `@MapKey("user_id")` on a DTO that does not have such a property.

When the value is a row Map, the key path must correspond to the actual key of that row Map after mapping. Thus, both the inner mapping and the outer key must be controlled.

## 4. Complete Example with DTO Values

Suppose table `app_user` has columns `id`, `display_name`, `email`, `team_id`, and `status`. Column `id` is the primary key; `team_id` represents the user's team.

### 4.1. Result Model

```java
package example.persistence;

public class UserSummary {
    private Long id;
    private String displayName;
    private Long teamId;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Long getTeamId() {
        return teamId;
    }

    public void setTeamId(Long teamId) {
        this.teamId = teamId;
    }
}
```

### 4.2. Mapper Interface

```java
package example.persistence;

import java.util.List;
import java.util.Map;

import org.apache.ibatis.annotations.MapKey;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    List<UserSummary> findByStatus(@Param("status") String status);

    @MapKey("id")
    Map<Long, UserSummary> indexByStatus(@Param("status") String status);

    Map<String, Object> findRawById(@Param("id") Long id);

    List<Map<String, Object>> findRawByStatus(@Param("status") String status);

    @MapKey("id")
    Map<Long, Map<String, Object>> indexRawByStatus(
        @Param("status") String status
    );
}
```

### 4.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.UserMapper">
    <resultMap id="userSummaryMap"
               type="example.persistence.UserSummary"
               autoMapping="false">
        <id property="id" column="user_id" javaType="java.lang.Long" />
        <result property="displayName" column="display_name" />
        <result property="teamId" column="team_id"
                javaType="java.lang.Long" />
    </resultMap>

    <resultMap id="rawUserMap" type="map" autoMapping="false">
        <id property="id" column="user_id" javaType="java.lang.Long" />
        <result property="displayName" column="display_name"
                javaType="java.lang.String" />
        <result property="email" column="email"
                javaType="java.lang.String" />
    </resultMap>

    <sql id="summaryColumns">
        id AS user_id, display_name, team_id
    </sql>

    <sql id="rawColumns">
        id AS user_id, display_name, email
    </sql>

    <select id="findByStatus" resultMap="userSummaryMap">
        SELECT <include refid="summaryColumns" />
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>

    <select id="indexByStatus" resultMap="userSummaryMap">
        SELECT <include refid="summaryColumns" />
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>

    <select id="findRawById" resultMap="rawUserMap">
        SELECT <include refid="rawColumns" />
        FROM app_user
        WHERE id = #{id}
    </select>

    <select id="findRawByStatus" resultMap="rawUserMap">
        SELECT <include refid="rawColumns" />
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>

    <select id="indexRawByStatus" resultMap="rawUserMap">
        SELECT <include refid="rawColumns" />
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>
</mapper>
```

Statements `findByStatus` and `indexByStatus` share the same SQL but have different result-collection contracts. Each method name still needs a matching statement ID; `@MapKey` does not redirect one method to another method's statement.

In `rawUserMap`, `property="displayName"` defines the key inside the row Map. Explicit `javaType` ensures values like `id` have the expected Java type rather than relying solely on JDBC metadata inference.

Separating the DTO resultMap from the row-Map resultMap also highlights that the outer Map created by `@MapKey` is not the object into which each SQL row is directly mapped.

### 4.4. Usage

```java
try (SqlSession session = factory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);

    Map<Long, UserSummary> users = mapper.indexByStatus("ACTIVE");
    UserSummary user = users.get(10L);

    Map<String, Object> rawUser = mapper.findRawById(10L);
    Map<Long, Map<String, Object>> rawIndex =
        mapper.indexRawByStatus("ACTIVE");
}
```

The example requires importing `SqlSession`, `Map`, and the corresponding result classes. `factory` must be constructed beforehand with Mappers and XML properly loaded.

`users.get(10L)` looks up by a `Long` key. The value inside `rawIndex.get(10L)` is one user's row Map, e.g., containing keys `id`, `displayName`, and `email` per the resultMap.

Standard results in this example are materialized in memory. They are not an incremental Cursor; do not treat the Map structure as a streaming mechanism for large datasets.

## 5. A Single-Row Map Does Not Need @MapKey

The method:

```java
Map<String, Object> findRawById(@Param("id") Long id);
```

has no `@MapKey`, so this case represents fetching one Map-structured result. SQL and resultMap must correspond to one expected row.

In the standard single-result SELECT path:

- No row: may return `null`.
- One result: returns the row Map.
- Multiple results: may throw `TooManyResultsException`.

Do not use `Map<String, Object>` to fetch arbitrarily many rows expecting column names to serve as keys with rows automatically grouped into lists inside.

To retrieve all rows as Maps, use:

```java
List<Map<String, Object>> findRawByStatus(@Param("status") String status);
```

To look up those rows by ID, use an outer Map with `@MapKey` as in the example.

Notably, declaring `Map<Long, UserSummary>` while forgetting `@MapKey` does not make MyBatis infer `id` from the first generic type argument. An unannotated Map method may take the single-result path, leading to result-count errors or outcomes incompatible with caller expectations.

## 6. resultType Refers to Each Item's Value, Not the Outer Map

With:

```java
@MapKey("id")
Map<Long, UserSummary> indexByStatus(@Param("status") String status);
```

if `resultType` is used instead of a resultMap, the declared type must be the individual object type:

```xml
<select id="indexByStatus" resultType="example.persistence.UserSummary">
    SELECT id,
           display_name AS displayName,
           team_id AS teamId
    FROM app_user
    WHERE status = #{status}
</select>
```

This snippet is an alternative to the identically named statement in the previous section, not an extra definition to load alongside it.

Do not set `resultType="java.util.Map"` just because the outer method returns Map when you still expect each value to be a `UserSummary`.

Conversely, with:

```java
@MapKey("id")
Map<Long, Map<String, Object>> indexRawByStatus(...);
```

each value is indeed a row Map. In that case, you can use `resultType="map"` with appropriate column labels or an explicit Map resultMap like in the example.

The difference lies in **the value type of each element**, while `@MapKey` decides how the collection of elements is organized into the outer Map.

## 7. Key Names: DTO Properties, Map Keys, and Column Labels

### 7.1. When the Value Is a DTO

`@MapKey("id")` reads the `id` property on each mapped object. If the DTO only has `userId`, use the matching name:

```java
@MapKey("userId")
Map<Long, SomeUserView> indexUsers();
```

`SomeUserView` is an illustrative class with property `userId` mapped accordingly. MyBatis does not treat `id`, `userId`, and `user_id` interchangeably as the same key path.

### 7.2. When the Value Is a Row Map

If using `resultType="map"` and SQL returns column `USER_ID`, the row Map may use keys matching labels provided by the driver. `@MapKey("id")` does not invent a missing `id` key inside that Map.

The `mapUnderscoreToCamelCase` setting assists convention-based lookup of Java properties in corresponding mappings. It does not guarantee converting every key in a Map result into camelCase.

For stable key names, use an explicit resultMap, just as `rawUserMap` mapped key `id` from column `user_id`. SQL aliases are also an option, though you should verify how the driver handles alias casing.

### 7.3. Keys Can Use Property Paths

MyBatis supports reading properties from results via paths. However, for nested keys you must ensure intermediate objects and the final value exist according to contract.

In most simple lookup tables, a flat, stable, non-null property such as ID keeps configuration readable and avoids missing-data issues along the path.

## 8. Duplicate Keys: Later Entries Can Replace Earlier Entries

Suppose after mapping there are three objects:

```text
UserSummary(id=10, teamId=1)
UserSummary(id=20, teamId=1)
UserSummary(id=30, teamId=2)
```

If you choose:

```java
@MapKey("teamId")
Map<Long, UserSummary> indexByTeam();
```

the first two objects share key `1`. The standard Map-population mechanism uses `put`, so a later object can replace the earlier one under the same key.

`@MapKey` does not automatically report duplicate keys, select the "latest" user per business rules, or wrap values into a list.

Even when SQL includes `ORDER BY`, "last row wins" only describes the side effect of processing order on the Map, not a reliable data selection strategy unless the SQL contract expresses it.

If one result per group is needed under a specific rule, express that rule in SQL or process explicitly and test it. If every user must be retained, do not use a single-value Map keyed by repeating `teamId`.

Additionally, a column being the primary key on the base table does not guarantee every flat query result has a distinct key. A one-to-many JOIN can repeat the same ID multiple times. You must consider uniqueness of **results after mapping**, not just of one source table.

## 9. @MapKey Is Not GROUP BY and Does Not Auto-Collect Lists

Declaring a grouped Map whose value is a List does not make MyBatis aggregate rows under each key:

```text
Map<teamId, List<UserSummary>>
```

This is a one-to-many grouping structure, distinct from indexing each result by a property.

Once you have a DTO list, you can group in Java:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

List<UserSummary> users = mapper.findByStatus("ACTIVE");

Map<Long, List<UserSummary>> usersByTeam = users.stream()
    .collect(Collectors.groupingBy(UserSummary::getTeamId));
```

This example assumes every `teamId` in the list is non-null. If users can lack a team, define an explicit policy before using that grouping collector.

If the requirement is returning a parent group object containing a user collection, a resultMap with `<collection>` and appropriate SQL may fit better. SQL `GROUP BY` summarizes data under SQL aggregation rules; it is not equivalent to grouping Java objects into lists.

## 10. NULL Keys and Empty Results

### 10.1. NULL Keys Are Not Prevented by the Annotation

If the key property is null, insertion into the Map depends on whether the Map implementation allows null keys. A Map allowing null may hold only one entry under the null key; other results with null keys overwrite each other in that entry.

Do not treat `@MapKey` as a NOT NULL constraint. Guard via schema, SQL, or data validation per contract.

With row Maps, a missing expected key can also lead to unexpected key values. With DTOs and an invalid property path, reflection errors can occur. Distinguish "property has value null" from "misspelled property name."

### 10.2. No Rows

In the standard lookup-Map path, a query with no results normally returns an empty Map. This differs from fetching a single row Map, which may return `null` when no record matches.

| Method | When No Matching Data Exists |
| --- | --- |
| Fetch one row as Map | Usually `null` |
| Fetch List of row Maps | Usually empty List |
| Fetch lookup Map via @MapKey | Usually empty Map |

All-NULL row cases or special resultMap configurations must be verified separately; do not equate them with zero-row queries.

### 10.3. NULL Columns in a Row Map

If a column like `email` is SQL NULL, whether key `email` appears may depend on `callSettersOnNulls`. With null-setting disabled accordingly, the Map might omit that key.

Two checks have different meanings:

```java
rawUser.containsKey("email");
rawUser.get("email");
```

`get` returning null is insufficient to conclude that the key exists and the column mapped to null. If the API requires every key to always be present, configure mapping and settings appropriately and test directly.

## 11. Key Types Must Be Mapped Properly

The generic `Map<Long, UserSummary>` does not automatically convert every number returned by JDBC into `Long`. Taking the key from a `Long` `id` property on a DTO establishes a clear contract through that property's mapping.

With untyped row Maps, the driver and metadata can influence the Java type of values. A number displaying as `10` in logs might actually be `Integer`, `Long`, or another numeric type.

In Java:

```java
Long.valueOf(10L).equals(Integer.valueOf(10)); // false
```

Thus, `index.get(10L)` may fail to find an entry whose actual key is an `Integer` with numeric value 10.

The complete example declared:

```xml
<id property="id" column="user_id" javaType="java.lang.Long" />
```

to specify the expected key type. The corresponding TypeHandler participates in converting the JDBC value into that Java type. For custom key types, ensure proper mapping, `equals`, and `hashCode`; generics in the signature do not substitute for those requirements.

`@MapKey` also does not automatically combine multiple columns into a composite key. If a composite key is required, intentionally design a key model and lookup construction.

## 12. Ordering, Pagination, and Memory

### 12.1. Map Ordering Is Not Guaranteed Automatically

SQL `ORDER BY id` determines the order in which the query returns results. However, the resulting Map does not automatically preserve that order; the Map implementation created by the object factory may not promise insertion ordering.

If an API needs an ordered sequence, `List` expresses it more directly. If an ordered Map is truly needed, control the Map type or convert explicitly into an appropriate structure and test the contract.

Do not rely on the coincidental iteration order of a `HashMap` in one run when building UI output or data exports.

### 12.2. Map Holds Only the Queried Data

If SQL is paginated, the Map indexes only that page's dataset. Not finding a key in the Map does not prove the record is absent from the database.

Similarly, if using `RowBounds`, do not assume MyBatis rewrote SQL into efficient server-side pagination. Inspect your project's actual pagination mechanism and executed SQL.

### 12.3. Indexing Has Memory Overhead

The standard lookup-Map path receives results and builds the Map structure in memory. For large datasets, there is overhead for entries, keys, and value objects.

`@MapKey` is convenient for a bounded result set requiring repeated key lookups within the same processing flow. It is not a memory-saving tool when reading millions of records.

For large datasets, bound the query scope, paginate, or consider `Cursor`/`ResultHandler` with proper resource management. Choose structures based on actual data consumption.

## 13. Scope of Responsibility of the Annotation

| Requirement | Does @MapKey Handle It Automatically? |
| --- | --- |
| Pick a result property as outer Map key | Yes |
| Generate WHERE clause by key | No |
| Guarantee unique or non-NULL keys | No |
| Group multiple values per key into a List | No |
| Convert all numeric keys to Long | No |
| Guarantee Map iteration order | No |
| Create a shared application cache | No |
| Auto-commit transactions | No |

When calling a Mapper repeatedly, returning a Map does not create a global cache. Local cache, second-level cache, and application caches have different scopes and policies.

When integrating Spring Boot, `@MapKey` remains part of the Mapper result contract. Transactions and session lifecycles follow MyBatis-Spring configuration; the annotation does not replace those components.

When serializing a numerically keyed Map to JSON, the serialization layer represents keys per JSON rules and library configuration. Do not infer that the external API shape keeps Java `Long` key types intact.

## 14. Verification and Diagnostics

| Symptom | What to Check |
| --- | --- |
| Map has fewer entries than expected objects | Duplicate keys, NULL keys, or object count altered by nested mapping |
| Multi-row query throws TooManyResultsException | Is a Map method missing `@MapKey` for an indexing use case? |
| Null key or property access error | Does the name in `@MapKey` match the mapped Java result? |
| `get(10L)` returns nothing despite seeing 10 in logs | Actual runtime key type and `equals` semantics |
| Row Map has key USER_ID instead of id | Column labels, aliases, driver behavior, and resultMap |
| NULL column becomes missing key | Null-setter settings and row-Map mapping |
| Map iteration does not follow SQL order | Map implementation and ordering contract |
| Map contains partial data | WHERE clause, pagination, and query scope |

In integration tests, include:

1. Two rows with distinct IDs to verify keys and values.
2. A zero-result query to verify an empty Map.
3. A duplicate-key scenario to observe entry replacement and fix the design if disallowed.
4. A nullable field in a row Map to verify key presence.
5. Assertions on runtime key type, not just printed string values.
6. A representative JOIN query if the lookup table is built from multiple tables.

Mocking a Mapper only verifies how a service uses a pre-built Map. It does not prove MyBatis reads the `@MapKey` property properly or maps key types accurately through JDBC.

These scenarios are guidance for project testing, not confirmation that the examples were executed in the current environment.

## 15. Self-Check

1. Why does a method returning `Map<String, Object>` for one row not need `@MapKey`?
2. For a DTO with property `id` populated from column `user_id`, which name should `@MapKey` reference?
3. Do two users with the same `teamId` automatically become a `List` under key `teamId`?
4. Does the generic `Map<Long, ...>` automatically coerce all numeric keys to `Long`?
5. With `ORDER BY` in SQL, is the Map guaranteed to preserve order?
6. When a lookup Map lacks key 99, can you conclude the database has no record with ID 99?
7. Why should you check both `containsKey` and `get` when a column can be NULL?

**Suggested Answers:**

1. That Map is the shape of a single result, not an index structure over multiple results.
2. Use the Java property name `id`; mapping already handled the difference from the column name.
3. No. A single value under the same key can be replaced; grouping requires an appropriate structure and processing step.
4. No. Actual types come from the mapped object or row Map.
5. No. Iteration order also depends on the Map implementation.
6. No, because the query may filter rows or return only one page of data.
7. `get` returning null can indicate either an absent key or a present key with a null value; those two states can differ per API contract.

Separate the two layers of the contract clearly: **what each individual result maps to, and how the collection of results is organized**. `@MapKey` handles organizing results into a lookup Map; accuracy of property names, key types, uniqueness, and data scope must still be designed in SQL and mappings.