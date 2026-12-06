# Calling selectOne and Handling Multiple Rows

`SqlSession.selectOne` is used when the query contract expects at most one result: return null if not found, return the object if one is found, and report an error if multiple objects are found. It does not mean "just take the first record."

Choosing `selectOne` is a declaration about result cardinality. SQL conditions, mappings, and data constraints must all support that declaration. When multiple results appear, distinguish between a query missing conditions, data violating uniqueness rules, a join multiplying rows, or simply a use case that actually needs to return a list.

## 1. The selectOne contract

Two common call forms:

```java
<T> T selectOne(String statement);
<T> T selectOne(String statement, Object parameter);
```

`statement` is the full ID of the mapped statement, usually in `namespace.id` form. `parameter` can be a single value, POJO, or Map according to the statement's parameter contract.

| Number of result elements after mapping | Standard behavior |
|---|---|
| 0 | Returns null |
| 1 | Returns the single element |
| Greater than 1 | Throws `TooManyResultsException` |

This check is implemented in [MyBatis's DefaultSqlSession](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/session/defaults/DefaultSqlSession.html), and the contract is described in the [Java API](https://mybatis.org/mybatis-3/java-api.html#statement-execution-methods).

The name `selectOne` does not make MyBatis automatically append `LIMIT 1`, create a unique constraint, or automatically deduplicate rows by business key.

## 2. Example: reading a user by business key

Assume that within a tenant, `email_key` is an email key already normalized by the application according to product rules. The use case requires at most one user for the pair `(tenant_id, email_key)`.

Result model:

```java
package com.example.users;

public class User {
    private Long id;
    private Long tenantId;
    private String emailKey;
    private String displayName;

    public User() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }
    public String getEmailKey() { return emailKey; }
    public void setEmailKey(String emailKey) { this.emailKey = emailKey; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) { this.displayName = displayName; }
}
```

XML Mapper:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.users.UserMapper">
    <resultMap id="userMap" type="com.example.users.User" autoMapping="false">
        <id column="id" property="id"/>
        <result column="tenant_id" property="tenantId"/>
        <result column="email_key" property="emailKey"/>
        <result column="display_name" property="displayName"/>
    </resultMap>

    <select id="findByEmailKey" resultMap="userMap">
        SELECT id, tenant_id, email_key, display_name
        FROM app_user
        WHERE tenant_id = #{tenantId}
          AND email_key = #{emailKey}
    </select>
</mapper>
```

Call using plain `SqlSession`:

```java
import java.util.HashMap;
import java.util.Map;
import org.apache.ibatis.session.SqlSession;

Map<String, Object> params = new HashMap<>();
params.put("tenantId", 10L);
params.put("emailKey", "an@example.test");

try (SqlSession session = sqlSessionFactory.openSession()) {
    User user = session.selectOne(
            "com.example.users.UserMapper.findByEmailKey", params);

    if (user == null) {
        // Translate into a not-found result per the application contract.
    } else {
        // Use the found user.
    }
}
```

The example assumes `SqlSessionFactory`, XML, and the Java model are properly registered. Input data should be validated before querying; Map keys must match placeholders.

Using the full ID avoids ambiguity when multiple Mappers have a statement named `findByEmailKey`. The `User` type on the Java side must also match the statement's mapping; the generic type on the call does not automatically convert SQL results into an arbitrary type.

## 3. Not found is a result, not the same error as multiple results

A service can represent the no-data case with `Optional`:

```java
import java.util.Optional;

User user = session.selectOne(statementId, params);
Optional<User> result = Optional.ofNullable(user);
```

Do not write directly:

```java
Optional<User> result = session.selectOne(statementId, params);
```

expecting the `SqlSession` call to automatically wrap the `User` object into an `Optional`. With this direct API, the generic type is not an instruction to transform the result at the caller's whim.

When using a MyBatis Mapper proxy with a signature supporting `Optional<User>`, the proxy can handle wrapping the result according to the Mapper contract. Either way, `Optional` does not turn multiple objects into one valid result.

Similarly, for a query that may return no rows, be careful when a Mapper returns a primitive type. A method returning `long` cannot receive null like `Long`. Do not choose a primitive just to avoid thinking about the not-found state.

Missing data may be a "not found" business outcome, whereas multiple results may be a query contract or data error. The two situations should not be collapsed into the same null value.

## 4. When does TooManyResultsException appear?

Illustrative data without a unique constraint:

| tenant_id | id | email_key |
|---|---|---|
| 10 | 1 | an@example.test |
| 10 | 2 | an@example.test |
| 20 | 3 | an@example.test |

Querying tenant `10` with email key `an@example.test` returns two users. `selectOne` reports an error, possibly with the message:

```text
Expected one result (or null) to be returned by selectOne(), but found: 2
```

Do not handle it by catching the error and returning null:

```java
// Loses the distinction between no data and non-unique data.
try {
    return session.selectOne(statementId, params);
} catch (org.apache.ibatis.exceptions.TooManyResultsException e) {
    return null;
}
```

Also do not arbitrarily pick one of the two users if the contract requires a unique identity. For cases like account lookup or identity data, picking arbitrarily can cause downstream business steps to act on the wrong record.

If you need to translate the technical error into an application domain error, preserve the cause:

```java
try {
    return session.selectOne(statementId, params);
} catch (org.apache.ibatis.exceptions.TooManyResultsException e) {
    throw new IllegalStateException(
            "Non-unique user result for the requested key", e);
}
```

The snippet above illustrates error classification for plain MyBatis. A real service can use a dedicated business exception and an appropriate response policy.

## 5. Investigate the cause instead of merely changing the API

Common causes:

| Cause | Example | Direction to fix |
|---|---|---|
| Missing tenant scope | Filtering only by `email_key` | Add the proper tenant condition and validate input |
| Unconstrained business key | Two users with the same email key in a tenant | Clean duplicate data and design a unique constraint |
| Dynamic SQL drops a required condition | When id is null, drops WHERE id | Reject invalid input; do not turn a key into an optional filter |
| Wrong AND/OR grouping | Tenant AND condition A OR condition B | Group logic according to business rules |
| Join multiplies rows | One user has multiple roles | Choose an appropriate projection, EXISTS, or mapping |
| Use case truly has multiple results | Searching by displayName | Return a list instead of promising a single result |
| Inconsistent data policy | Archived/soft-deleted records also satisfy the condition | Align query and uniqueness rules with business policy |

A useful diagnostic sequence:

1. Confirm the statement ID, the SQL after dynamic processing, and representative bind values/types.
2. Run the corresponding query in the right database/schema and inspect the result keys.
3. Distinguish two distinct root records from two SQL rows produced from the same record due to a join.
4. Check existing constraints and the uniqueness definition the product truly requires.
5. Fix the contract or data at the proper layer and re-verify 0, 1, and multiple results.

Changing `selectOne` to `selectList` can help inspect data during diagnosis, but it does not fix a violated uniqueness rule on its own.

## 6. Multiple SQL rows are not always multiple root objects

`selectOne` checks the size of the result list after mapping. With standard flat mapping, each row typically becomes one element. With nested result maps, multiple joined rows can be aggregated into a single root object containing a collection.

Example:

| order_id | line_id | sku |
|---|---|---|
| 100 | 501 | SKU-A |
| 100 | 502 | SKU-B |
| 100 | 503 | SKU-C |

If each row is mapped into a flat DTO, there are three elements and it does not fit `selectOne`. However, if the mapping identifies one `OrderDetail` with id `100` and a collection of three order lines, the root object list may have only one element.

A conceptual result map:

```xml
<resultMap id="orderDetailMap" type="com.example.orders.OrderDetail">
    <id column="order_id" property="id"/>
    <collection property="lines" ofType="com.example.orders.OrderLine">
        <id column="line_id" property="id"/>
        <result column="sku" property="sku"/>
    </collection>
</resultMap>
```

The example assumes the classes have the corresponding properties and getters/setters. The mapping must have accurate parent/child identifiers, clear column aliases, and properly scoped query conditions. For composite identifiers, include enough components so distinct entities are not merged by mistake.

Do not arbitrarily alter `<id>` to force multiple users into a single object and hide a cardinality error. Result mapping must reflect real data. Nested result aggregation is described in [MyBatis's collection documentation](https://mybatis.org/mybatis-3/sqlmap-xml.html#collection).

## 7. Enforce the uniqueness contract at the database

If the business logic requires a unique email key within a tenant, use an appropriate constraint, such as:

```sql
ALTER TABLE app_user
ADD CONSTRAINT uq_app_user_tenant_email_key
UNIQUE (tenant_id, email_key);
```

This is a schema design example, not an instruction to run immediately on production data. Before adding a constraint, determine duplicate groups, data cleanup handling, and the semantics of `email_key`, null, collation, and archival/soft-delete policies.

Do not assume every product shares the same email normalization rules. Input key normalization and database comparison/constraint rules must stay consistent with application policy.

A unique constraint protects when two concurrent transactions create data. A "SELECT first to check absence then INSERT" approach still has a race window without proper database protection.

`selectOne` is a read-time check, not a lock preventing subsequent writes. Even a currently unique result does not prove the data will remain so across subsequent business steps without proper constraints and transactions.

## 8. When is LIMIT 1 right, and when does it hide a bug?

Adding `LIMIT 1` to make `TooManyResultsException` go away changes the contract from "result must be unique" to "return at most one of the results." If the business logic requires uniqueness, that approach hides the problem instead of fixing it.

Conversely, choosing one record by priority order can be a valid requirement. For example, retrieving the latest login event of a user on PostgreSQL/MySQL:

```sql
SELECT id, user_id, occurred_at
FROM login_event
WHERE tenant_id = #{tenantId}
  AND user_id = #{userId}
ORDER BY occurred_at DESC, id DESC
LIMIT 1
```

Having multiple events is normal. The SQL query selects the latest event, using `id` as a tie-breaker when timestamps match. The method should have an intent-revealing name like `findLatestByUser`, rather than describing it as an inherently unique key.

Limit syntax differs across databases. Do not assume `LIMIT` works everywhere. For a one-to-many join query building an object graph, limiting to one SQL row can also drop child elements; limit by the root parent object unit instead.

If you only need to know whether data exists, design an existence query suitable for the database or a count query. Do not load entire objects and relations just to check for non-null.

## 9. selectOne does not guarantee reading only one row or stopping at the second row

In the default implementation, `selectOne` invokes `selectList` logic and then checks the element count. Therefore, do not treat it as a database-side row-limiting mechanism or an automatic optimization for very large duplicate datasets.

If you are handling legacy data that cannot yet be constrained and only need to distinguish 0, 1, and many, you can design a flat query limited to at most two rows to detect violations with bounded cost. Example on PostgreSQL/MySQL:

```sql
SELECT id, tenant_id, email_key, display_name
FROM app_user
WHERE tenant_id = #{tenantId}
  AND email_key = #{emailKey}
ORDER BY id
LIMIT 2
```

Read with `selectList` and check:

```java
List<User> users = session.selectList(statementId, params);
if (users.isEmpty()) {
    return null;
}
if (users.size() == 1) {
    return users.get(0);
}
throw new IllegalStateException("At least two users match the requested key");
```

This is a deliberate reading strategy, not a replacement for a unique constraint. The number `2` is a bound for detecting "many," not the total count of duplicate records. This approach also needs review if the statement builds an object graph via joins, because limiting SQL rows is not equivalent to limiting root objects.

Do not run `COUNT` followed by a data retrieval query just to dodge the error while ignoring concurrency. Two statements add overhead and data can change between them depending on transaction boundaries and isolation level.

## 10. COUNT and null results are two different concepts

The query:

```sql
SELECT COUNT(*)
FROM app_user
WHERE tenant_id = #{tenantId}
  AND email_key = #{emailKey}
```

normally returns one aggregate row even when there are no matching records; the count value is then `0`. By contrast, a statement with `GROUP BY` can return multiple groups and is not automatically suitable for `selectOne`.

Additionally, a scalar query returning a SQL NULL column can lead to a Java null result even though SQL returned one row. For some object mappings, how a row with all-null columns is handled also depends on configuration. Therefore, "Java null" is not universal proof that the database returned zero rows.

In the `User` example, the query selects a non-null identifier column as well, making it clearer to distinguish a real record from the not-found case. If you select only a nullable property, design the result so "record exists with null value" is not confused with "no record exists."

## 11. Differences when running through Spring Boot/MyBatis-Spring

In plain MyBatis, cardinality errors are usually observed directly as `TooManyResultsException`. When calling through a Mapper managed by MyBatis-Spring, the exception may be translated or wrapped into an exception from Spring's data access hierarchy.

Do not catch only a single exception type at the service layer assuming it covers every call path, and do not catch all exceptions and return "not found." Verify the actual integration path, preserve the cause, and translate errors at the appropriate boundary.

`SqlSessionTemplate` manages sessions according to Spring transactions and performs exception translation; see [MyBatis-Spring documentation on SqlSession](https://mybatis.org/spring/sqlsession.html).

Do not manually close a Spring-managed session with `try-with-resources` as in the plain MyBatis examples. Also do not share a `DefaultSqlSession` across multiple threads. Session and transaction ownership must stay consistent with the integration model in use.

## 12. Verifying all three cardinality branches

Minimum scenarios for a flat query expected to be unique:

| Data | Result to verify |
|---|---|
| No matching record | Returns null or empty Optional per application layer contract |
| Exactly one record | Correct object, properties, and tenant |
| Two matching records | Non-uniqueness error; does not arbitrarily return one record |
| Same email key in another tenant | Not treated as duplicate in a properly tenant-scoped query |
| Dynamic condition missing required input | Rejected or does not broaden the query |
| Join one parent with multiple children | Behavior matches result mapping, not just looking at SQL row count |
| Query selecting the latest record | Complete ordering and limit rules match intent |
| Call through Spring | Error type/cause handled according to the integration path |

If the production schema already has a unique constraint, you cannot validly insert duplicate data to test directly on that table. You can verify the error branch using a test fixture/mapping with multi-row cardinality, while testing the constraint by confirming that a duplicate write is rejected. There is no need to remove protection from the real schema just to provoke a read error.

Use a real Mapper or `SqlSession` in integration tests. Mocking to return a preset `User` cannot verify how `selectOne` reacts to multiple elements, dynamic SQL branches, or how joins affect mapping.

The contract to preserve is at most one result object matching the query's true semantics. When multiple results occur, fix the condition, schema, mapping, or return type to suit the use case; only select the first record when that itself is an explicitly defined business rule.