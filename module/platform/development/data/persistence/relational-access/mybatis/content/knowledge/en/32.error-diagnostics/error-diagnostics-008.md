# TooManyResultsException When a Query Expects One Record

In MyBatis, a mapper method returning a single object normally expresses a contract: the query is allowed to produce at most one result. When the actual query produces multiple results, MyBatis can throw:

```text
org.apache.ibatis.exceptions.TooManyResultsException:
Expected one result (or null) to be returned by selectOne(), but found: 2
```

This error does not mean the database failed to execute the SQL. The database may have returned completely valid data for the statement sent. The problem lies in the mismatch between **how many results the query produced** and **how many results the caller accepts**.

This lesson in the **Error Diagnostics** chapter of **MYBATIS** focuses on identifying query contracts, inspecting SQL conditions, data, joins, and `resultMap`. The goal is to fix the actual cause, keep SQL-to-Java object mapping consistent, and avoid hiding non-unique data with an arbitrary row limit.

## 1. What does selectOne actually require?

Behaviorally, `SqlSession.selectOne` handles results according to this rule:

| Mapped result count | Behavior |
|---|---|
| 0 | Returns `null` |
| 1 | Returns that object |
| 2 or more | Throws `TooManyResultsException` |

You can picture this in pseudocode:

```java
List<User> results = selectList(statementId, parameter);

if (results.size() == 1) {
    return results.get(0);
}
if (results.size() > 1) {
    throw new TooManyResultsException(...);
}
return null;
```

This is a behavioral explanation model, not code to copy into a service. It illustrates that `selectOne` does not silently pick the first row and discard the rest.

A mapper like the following typically uses the single-result execution path:

```java
User findByEmail(@Param("email") String email);
```

If SQL returns two `User` objects, having `User` as the return type does not make MyBatis automatically choose one object.

`Optional<User>` does not turn the query into taking the first element either. It represents the possibility of zero results at the Java API level; having multiple results still violates the single-result contract.

### "One record" must be understood at the mapping layer

With flat mapping via `resultType`, each SQL row typically produces one result object. In that case, two rows usually mean two results.

With a `resultMap` using nested result mapping for a one-to-many relationship, multiple joined rows can be folded into a single root object with its child collection. Thus, the count in the error message is the number of top-level mapped results `selectOne` received, not always the physical row count of the JDBC result set.

This distinction matters especially when one user has many roles or one order has many line items.

## 2. Reproducing the error from an email lookup query

Mapper:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    User findByEmail(@Param("email") String email);
}
```

XML:

```xml
<mapper namespace="example.persistence.UserMapper">
    <select id="findByEmail" resultType="example.domain.User">
        SELECT id,
               tenant_id AS tenantId,
               normalized_email AS normalizedEmail
        FROM app_user
        WHERE normalized_email = #{email}
    </select>
</mapper>
```

Data:

| id | tenant_id | normalized_email |
|---:|---:|---|
| 101 | 7 | learner@example.test |
| 202 | 8 | learner@example.test |

Call:

```java
User user = mapper.findByEmail("learner@example.test");
```

The SQL finds two users in two different tenants. If the business rule is that email is unique only **within each tenant**, the query is missing part of the business key.

Revised mapper:

```java
User findActiveByEmail(
        @Param("tenantId") long tenantId,
        @Param("email") String normalizedEmail);
```

Corresponding XML:

```xml
<select id="findActiveByEmail" resultType="example.domain.User">
    SELECT id,
           tenant_id AS tenantId,
           normalized_email AS normalizedEmail
    FROM app_user
    WHERE tenant_id = #{tenantId}
      AND normalized_email = #{email}
      AND deleted_at IS NULL
</select>
```

Adding tenant and deletion status is only right if that defines the uniqueness scope specified by the business domain. If two non-deleted accounts still share an email in the same tenant, fix the data and constraints instead of piling on arbitrary filters just to leave one row.

## 3. Start with the result-cardinality contract

Before editing SQL, establish what the method requires:

| Business contract | Suitable API shape | What must be guaranteed |
|---|---|---|
| At most one entity by key | `User` or `Optional<User>` | Key and query predicates must uniquely identify it |
| Exactly one entity required | Single object plus explicit missing-entity handling | MyBatis allows 0 results, so the application layer must enforce the requirement |
| Multiple matching entities possible | `List<User>` or appropriate multi-result API | Caller processes the entire result set |
| One prioritized entity wanted | Single object | SQL must define deterministic ordering and limiting intentionally |
| Only existence needs checking | Boolean or count via appropriate SQL | Do not load a list of entities just to check existence |

Do not change `User` to `List<User>` merely to make the exception vanish if business rules still require uniqueness. Conversely, do not force an inherently multi-result search into a single-object API.

A `Map<String, Object>` representing one row's columns does not turn a method into a multi-row API either. In mappers, returning an indexed map via `@MapKey` is a different case designed under its own multi-result contract.

## 4. First cause group: missing or wrong filter predicates

### 4.1 Missing part of the business key

Common situations:

- Looking up by `username` when the uniqueness rule is `(tenant_id, username)`.
- Looking up by product code when store ID is also required.
- Looking up by version number when entity ID is also required.
- Looking up by email without aligning normalization and comparison rules.

Compare the SQL against the business key definition, not merely against the method name. A name like `findUniqueUser` does not make data unique.

### 4.2 Dynamic SQL predicate dropped

Dangerous example for an API expecting a single account:

```xml
<select id="findActiveByEmail" resultType="example.domain.User">
    SELECT id, normalized_email AS normalizedEmail
    FROM app_user
    <where>
        tenant_id = #{tenantId}
        <if test="email != null and email != ''">
            AND normalized_email = #{email}
        </if>
        AND deleted_at IS NULL
    </where>
</select>
```

When `email` is blank, the SQL becomes a query for all active accounts in the tenant. Since the mapper returns one `User`, a multiple-results error naturally follows.

If email is a mandatory lookup predicate, validate input before calling the mapper and keep the predicate unconditional:

```java
if (normalizedEmail == null || normalizedEmail.isBlank()) {
    throw new IllegalArgumentException("Email is required");
}

return mapper.findActiveByEmail(tenantId, normalizedEmail);
```

```xml
WHERE tenant_id = #{tenantId}
  AND normalized_email = #{email}
  AND deleted_at IS NULL
```

If you need a search screen with optional filters, create a separate multi-result search API. Using one statement for both unique lookup and open-ended search easily blurs the contract.

### 4.3 Missing parentheses when mixing AND and OR

The following SQL can widen scope unexpectedly:

```sql
WHERE tenant_id = ?
  AND username = ?
   OR normalized_email = ?
```

Due to operator precedence, the email condition is not scoped by `tenant_id` as the author may have intended.

If the intent is to search within the same tenant:

```sql
WHERE tenant_id = ?
  AND (username = ? OR normalized_email = ?)
```

Even with parentheses added, the query can still match two people: one matching username and another matching email. Define how the business handles that case rather than assuming `OR` preserves uniqueness.

## 5. Second cause group: data is no longer unique

Some queries already have complete predicates yet data violates business rules.

Example check for duplicate active emails within a tenant:

```sql
SELECT tenant_id,
       normalized_email,
       COUNT(*) AS duplicate_count
FROM app_user
WHERE deleted_at IS NULL
GROUP BY tenant_id, normalized_email
HAVING COUNT(*) > 1;
```

This query serves data diagnosis. It does not decide which record to keep. Merging or removing records requires examining foreign-key references, business history, and data ownership rules.

### Why checking before insert can still produce duplicates

A flow like this:

```text
Request A: email does not exist yet
Request B: email does not exist yet
Request A: insert
Request B: insert
```

Without a matching database constraint, both requests can insert successfully. Service-level checks provide early user feedback, yet they do not replace a uniqueness constraint under concurrent requests.

After cleaning up existing data, add a constraint matching the business scope. For example, if email must be unique within a tenant across all history, design a unique constraint on `(tenant_id, normalized_email)`.

If email only needs to be unique among non-deleted accounts, PostgreSQL supports a partial unique index like this:

```sql
-- PostgreSQL example.
-- tenant_id and normalized_email are designed as NOT NULL.
CREATE UNIQUE INDEX uq_app_user_active_email
    ON app_user (tenant_id, normalized_email)
    WHERE deleted_at IS NULL;
```

Syntax and conditional-uniqueness capabilities depend on the database engine. Do not copy this partial index verbatim to every database.

Also define clearly how emails are normalized and how the database compares strings. A unique constraint on raw values may not match a lookup using a normalization function or a different collation. Database uniqueness must align with the semantics the mapper uses.

## 6. Third cause group: joins multiplying rows

One account has many roles. The SQL below can return multiple rows even though `u.id` is a primary key:

```sql
SELECT u.id,
       u.display_name,
       r.name AS role_name
FROM app_user u
JOIN app_user_role ur ON ur.user_id = u.id
JOIN app_role r ON r.id = ur.role_id
WHERE u.id = ?;
```

Returned data:

| id | display_name | role_name |
|---:|---|---|
| 101 | Linh | READER |
| 101 | Linh | EDITOR |

The primary key on `app_user` only guarantees one user row in that table. It does not guarantee a joined result has only one row.

### 6.1 If you only need the user and an existence condition

Suppose the goal is to fetch a user if they have at least one active role. Instead of joining and turning each role into a result row, use `EXISTS`:

```xml
<select id="findUserWithActiveRole" resultType="example.domain.User">
    SELECT u.id,
           u.display_name AS displayName
    FROM app_user u
    WHERE u.id = #{userId}
      AND EXISTS (
          SELECT 1
          FROM app_user_role ur
          JOIN app_role r ON r.id = ur.role_id
          WHERE ur.user_id = u.id
            AND r.active = TRUE
      )
</select>
```

This example assumes the database uses a boolean type compatible with `TRUE`. The existence predicate does not bring role rows into the outer result set. With `u.id` unique, the outer query returns at most one user row.

`DISTINCT` can also collapse completely identical rows under an appropriate projection, yet you must examine what columns are selected. If `role_name` stays in the projection, the two rows in the example are not identical and will not be collapsed by `DISTINCT`.

### 6.2 If you need the user along with the list of roles

Here multiple SQL rows are needed to represent one root object with multiple child objects. Use an appropriate `resultMap`:

```xml
<resultMap id="userWithRolesMap" type="example.domain.User">
    <id property="id" column="user_id"/>
    <result property="displayName" column="display_name"/>

    <collection property="roles"
                ofType="example.domain.Role"
                notNullColumn="role_id">
        <id property="id" column="role_id"/>
        <result property="name" column="role_name"/>
    </collection>
</resultMap>

<select id="findWithRoles" resultMap="userWithRolesMap">
    SELECT u.id AS user_id,
           u.display_name,
           r.id AS role_id,
           r.name AS role_name
    FROM app_user u
    LEFT JOIN app_user_role ur ON ur.user_id = u.id
    LEFT JOIN app_role r ON r.id = ur.role_id
    WHERE u.id = #{userId}
</select>
```

This example assumes `User` has properties `id`, `displayName`, `roles`, and `Role` has `id`, `name`, with instantiation and property-access mechanisms compatible with your MyBatis setup.

`user_id` identifies the root object; `role_id` identifies each child item. Rows sharing the same user can then be folded into a single `User` with multiple roles.

Do not include `role_id` in the `<id>` group of the `User` object just to differentiate join rows. If the root object's identity key changes per role, MyBatis may construct multiple root objects and `selectOne` will still fail.

Conversely, do not arbitrarily force mapping keys to match so different entities collapse into one object. A `resultMap` must represent true data identity, not serve as a tool to hide duplicate data.

## 7. Fourth cause group: scalar queries still returning multiple rows

A numeric return type does not guarantee SQL yields only one row.

Example mapper expecting a single number:

```java
long countActiveUsers();
```

Yet the SQL returns one row per tenant:

```sql
SELECT COUNT(*)
FROM app_user
WHERE deleted_at IS NULL
GROUP BY tenant_id;
```

If there are multiple tenants, MyBatis receives multiple numeric results and can throw `TooManyResultsException`.

If you want the total user count, remove `GROUP BY` when that matches the requirement:

```sql
SELECT COUNT(*)
FROM app_user
WHERE deleted_at IS NULL;
```

If you want per-tenant statistics, the mapper must return a list of objects containing `tenantId` and `userCount`:

```sql
SELECT tenant_id AS tenantId,
       COUNT(*) AS userCount
FROM app_user
WHERE deleted_at IS NULL
GROUP BY tenant_id;
```

Improperly structured `UNION ALL` statements or subqueries can also cause an ostensibly scalar query to return multiple rows. Always execute and inspect the SQL result shape, not just the Java return type.

## 8. When is limiting to one row permitted?

If the contract is "find the exact entity by unique key", adding `LIMIT 1` merely erases evidence of duplicate data or missing predicates. It can return an arbitrary account while the caller treats it as the unique account.

If the contract truly is "get the latest event", limiting to one row is part of the requirement. In that case, a deterministic sort order must be defined.

PostgreSQL or MySQL example:

```sql
SELECT id, user_id, created_at, event_type
FROM user_event
WHERE user_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 1;
```

`id DESC` breaks ties when multiple events share the same creation timestamp. If `id` is a unique key, this ordering combination deterministically picks a prioritized row in the current data state.

The mapper name should reflect that intent:

```java
UserEvent findLatestEvent(@Param("userId") long userId);
```

Limiting syntax depends on the database, such as `TOP` or `FETCH FIRST` in other systems. What must stay consistent is the contract of picking one element by ordering, not pretending the underlying dataset is unique.

If you need the latest event per user, the result can still contain multiple users. That is a "one row per group" problem, not one row for the whole query.

## 9. Diagnostic workflow from exception to cause

### Step 1: Identify the single-result call path

Locate the statement ID and mapper method causing the error. Check whether the return type is a single object, `Optional`, scalar, or a direct `SqlSession.selectOne` call.

In Spring Boot, the exception may be wrapped by the MyBatis Spring integration layer. Look for `TooManyResultsException` in the cause chain rather than reading only the outermost exception name.

### Step 2: Capture the exact SQL and parameters of the failing call

Inspect the SQL after dynamic conditions, bound parameters, tenant, schema, and active datasource. The same mapper can generate different SQL when a filter is empty or when a `choose` branch runs.

When testing manually, use the same data scope and relevant transaction conditions. A query run against a different database, different tenant, or after data changed does not prove the prior call had only one result.

Collect only the parameters necessary for diagnosis in accordance with the application's logging practices; avoid turning a result-count investigation into logging full personal data.

### Step 3: Compare SQL rows with mapped objects

If flat SQL returns two rows with two different entity IDs, inspect filter predicates and uniqueness.

If joined SQL returns multiple rows with the same root ID, determine whether they are valid child elements and whether `resultMap` models that structure accurately.

If SQL returns multiple scalars, inspect `GROUP BY`, `UNION`, and aggregation branches.

### Step 4: Pick the fix according to the contract

```mermaid
flowchart TD
    A[Query produces multiple results] --> B{Does business allow multiple?}
    B -->|Yes| C[Design multi-result API]
    B -->|No| D{Need selection by priority order?}
    D -->|Yes| E[Deterministic ORDER BY and appropriate limit]
    D -->|No| F[Check keys, predicates, and unique data]
    F --> G{Multiple rows from one-to-many?}
    G -->|Yes| H[Fix SQL or resultMap to match intended structure]
    G -->|No| I[Fix data and business constraints]
```

### Step 5: Test 0, 1, and multiple result cases

Do not test only the "happy path" with exactly one record. Edge cases confirm the contract:

- Not found: returns `null`, `Optional.empty()`, or business error per design.
- Exactly one matching entity: returns the right entity in the right tenant.
- Multiple entities when uniqueness was expected: surfaces an error or is prevented at write time by database constraints.
- Multiple valid child rows: still builds one root object with all collection elements.

## 10. Regression test example using a real mapper

The example below uses MyBatis Spring Boot Test, JUnit 5, and H2 in an isolated test database. The mapper returns only IDs to focus on result count without depending on domain classes.

```java
package example.persistence;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface UserLookupMapper {

    @Select("SELECT id FROM app_user "
            + "WHERE tenant_id = #{tenantId} "
            + "AND normalized_email = #{email} "
            + "AND deleted_at IS NULL")
    Long findActiveIdByEmail(
            @Param("tenantId") long tenantId,
            @Param("email") String normalizedEmail);
}
```

The test intentionally inserts data including a duplicate within the same tenant:

```java
package example.persistence;

import org.apache.ibatis.exceptions.TooManyResultsException;
import org.junit.jupiter.api.Test;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.jdbc.Sql;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@MybatisTest
@Sql(statements = {
        "CREATE TABLE app_user ("
                + "id BIGINT PRIMARY KEY, "
                + "tenant_id BIGINT NOT NULL, "
                + "normalized_email VARCHAR(320) NOT NULL, "
                + "deleted_at TIMESTAMP)",
        "INSERT INTO app_user VALUES "
                + "(1, 7, 'shared@example.test', NULL)",
        "INSERT INTO app_user VALUES "
                + "(2, 7, 'shared@example.test', NULL)",
        "INSERT INTO app_user VALUES "
                + "(3, 8, 'shared@example.test', NULL)",
        "INSERT INTO app_user VALUES "
                + "(4, 7, 'unique@example.test', NULL)"
})
class UserLookupMapperTest {

    @Autowired
    private UserLookupMapper mapper;

    @Test
    void distinguishesZeroOneAndMultipleResults() {
        assertEquals(
                Long.valueOf(4L),
                mapper.findActiveIdByEmail(7L, "unique@example.test"));

        assertEquals(
                Long.valueOf(3L),
                mapper.findActiveIdByEmail(8L, "shared@example.test"));

        assertNull(
                mapper.findActiveIdByEmail(7L, "missing@example.test"));

        RuntimeException failure = assertThrows(
                RuntimeException.class,
                () -> mapper.findActiveIdByEmail(
                        7L, "shared@example.test"));

        assertTrue(hasCause(failure, TooManyResultsException.class));
    }

    private static boolean hasCause(
            Throwable failure,
            Class<? extends Throwable> expectedType) {
        for (Throwable current = failure;
                current != null;
                current = current.getCause()) {
            if (expectedType.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

This example assumes a clean test database and that the mapper falls within the application's scan scope. If the project already uses migrations to build the schema, prepare fixtures via that mechanism instead of recreating tables with the same name.

Traversing the cause chain verifies `TooManyResultsException` even when Spring wraps the exception. Simply catching any `RuntimeException` is insufficient: an SQL syntax error could also pass that check if the cause is not verified.

The fixture intentionally omits a unique constraint to illustrate diagnosing legacy duplicate data. Once the production schema has a uniqueness constraint, also test that duplicate writes are rejected by the database. Do not drop production constraints just to keep a test reproducing this exception.

Mocking a mapper and configuring it to return a `User` will not test `selectOne`, SQL, or `resultMap`. For this error, at least one test must run through a real mapper and MyBatis.

## 11. Approaches that easily mask the bug

| Workaround | Hidden problem | Cause-based fix |
|---|---|---|
| Adding `LIMIT 1` to a key lookup | Duplicate data or missing predicate | Fix keys, predicates, and constraints |
| Switching mapper to `List` and taking first element | Uniqueness contract is no longer checked | Return a list only if business allows multiples |
| Catching exception and returning `null` | Confuses inconsistent data with not found | Keep the error and fix data or SQL |
| Adding `DISTINCT` indiscriminately | Can hide broken joins; may not reduce rows | Check projections and relations before editing SQL |
| Clearing cache as main fix | Does not alter contract or uniqueness | Inspect SQL, data, and mapping in proper scope |
| Changing `<id>` so all rows share key | Merges distinct entities wrongly | Map root and child identities accurately |
| Increasing timeout or changing pool | Unrelated to mapped result count | Trace the cause of `TooManyResultsException` |

`selectOne` is neither a database uniqueness constraint nor an optimization that loads only one row. If SQL lacks predicates and returns a large dataset, the error surfaces only after building the result list in the corresponding execution path. Fixing predicates early improves both correctness and query cost.

When facing `TooManyResultsException`, clearly determine **why the call is entitled to expect one result**. If the answer is a business key, verify that key in SQL and schema. If the answer is choosing a prioritized record, express that rule in SQL. If multiple rows merely represent child elements of one entity, design `resultMap` to map that structure cleanly.