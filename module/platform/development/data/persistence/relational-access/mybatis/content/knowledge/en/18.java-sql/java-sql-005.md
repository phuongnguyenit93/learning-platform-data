# Preserving Parameter Binding When Building SQL in Java

Building SQL in Java does not mean inserting values directly into query strings. With MyBatis, Java should decide **which SQL fragments appear**, while input values remain represented by `#{...}` so MyBatis binds them via JDBC.

A Provider can return a string containing `#{query.status}` just like SQL in XML. MyBatis then generates `?`, records how to extract the value from the parameter object, and uses a `TypeHandler` to set it on the prepared statement. Preserving this path ensures dynamic queries do not break the designed name, data type, and null-handling contracts.

## 1. Separating Query Structure from Data Values

The two parts of a query serve different roles:

```text
SQL Structure:
  SELECT, FROM, JOIN, column names, comparison operators, number of placeholders

Values:
  tenantId, email, status, timestamp, amount, each id in a list
```

Correct example:

```java
SQL sql = new SQL()
        .SELECT("u.id")
        .FROM("app_user u")
        .WHERE("u.tenant_id = #{tenantId}")
        .WHERE("u.email = #{email}");
return sql.toString();
```

Example that loses binding:

```java
return "SELECT id FROM app_user WHERE tenant_id = " + tenantId
        + " AND email = '" + email + "'";
```

In the second example, `email` has become part of SQL syntax. Quotes in data can break the statement or alter its meaning. Manually replacing quotes with escape sequences does not fully replace JDBC binding.

`org.apache.ibatis.jdbc.SQL` only assembles clauses. It does not distinguish a safe fragment from a fragment containing interpolated data. Using the builder with placeholders is illustrated in the [SQL Builder documentation](https://mybatis.org/mybatis-3/statement-builders.html).

## 2. The Path of a Placeholder in MyBatis

```text
Mapper receives arguments
    -> Parameter object/namespace is formed
    -> Provider generates SQL still containing #{...}
    -> MyBatis creates BoundSql and ParameterMapping
    -> PreparedStatement receives SQL with ?
    -> TypeHandler binds each value
    -> Database executes
```

If the Provider returns:

```sql
SELECT id FROM app_user
WHERE tenant_id = #{query.tenantId}
  AND status = #{query.status,jdbcType=VARCHAR}
```

then JDBC receives SQL shaped like:

```sql
SELECT id FROM app_user
WHERE tenant_id = ?
  AND status = ?
```

Information about `query.tenantId` and `query.status` is not lost; it is kept in the mappings so MyBatis locates the right value for each position. See the [MyBatis parameters documentation](https://mybatis.org/mybatis-3/sqlmap-xml.html#parameters).

Do not replace `#{...}` with `?` manually inside a Provider just because JDBC ultimately uses `?`. Under standard MyBatis usage, a hand-written `?` does not automatically have a corresponding `ParameterMapping` telling MyBatis which property to read and how to bind its type.

Nor should you call `toString()` on dates/times or monetary amounts to concatenate them into SQL. Keep appropriate Java types such as `BigDecimal`, temporal types, or numeric wrappers so MyBatis and the driver convert them according to the configured mappings.

## 3. Distinguishing #{...}, ${...}, and Quotes

| Representation | Role |
|---|---|
| `#{email}` | Value placeholder bound by MyBatis |
| `${email}` | Inserts content directly into the SQL string, not value binding |
| Hand-written `?` in Provider | JDBC parameter marker without an automatic MyBatis property mapping |
| `'#{email}'` | Places placeholder inside SQL quotes, breaking binding usage |

Do not wrap placeholders in quotes:

```java
// Correct
sql.WHERE("u.email = #{query.email,jdbcType=VARCHAR}");

// Incorrect usage
sql.WHERE("u.email = '#{query.email}'");
```

MyBatis does not need quotes to know a value is a string. The value type and `TypeHandler` govern how it is set on the statement. Quotes around a placeholder can cause the database/driver to see `?` as a character inside a string literal or raise a parameter count error.

For `LIKE`, construct the pattern as an input value and bind the entire pattern:

```java
sql.WHERE("u.email LIKE #{query.emailPattern,jdbcType=VARCHAR}");
```

Do not build SQL patterns such as `LIKE '%#{term}%'`. If the application needs to search for literals containing `%` or `_`, a `LIKE` wildcard-escaping policy is also required; that is a search-semantics issue, distinct from binding to separate data from SQL structure.

## 4. Placeholder Names Must Follow the Mapper Parameter Structure

Mapper example:

```java
@SelectProvider(type = UserSqlProvider.class, method = "search")
List<Long> search(@Param("query") UserSearch query);
```

The search object lives under the root name `query`. The Provider can accept that object:

```java
public static String search(@Param("query") UserSearch query) {
    return "SELECT id FROM app_user "
            + "WHERE tenant_id = #{query.tenantId}";
}
```

Two naming contracts must be preserved:

1. The name allowing MyBatis to select the argument for the Provider method, here `@Param("query")`.
2. Placeholder paths in the SQL, resolved against the Mapper method's parameter structure.

Even though the Provider body receives the `UserSearch query` variable directly, the returned SQL is still bound from the original Mapper call. Therefore, `#{query.tenantId}` is the appropriate path; do not change it to `#{tenantId}` just because you are inside the Provider method.

How `BoundSql` continues to use the parameter object is shown in [MyBatis ProviderSqlSource](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/builder/annotation/ProviderSqlSource.html).

Common input shapes:

| Mapper Signature | Typical Placeholder |
|---|---|
| `find(@Param("tenantId") Long tenantId)` | `#{tenantId}` |
| `find(UserSearch query)` with an unnamed POJO | `#{tenantId}` matching the POJO property |
| `find(@Param("query") UserSearch query)` | `#{query.tenantId}` |
| Multiple arguments with `@Param` | Use each declared name, e.g. `#{tenantId}`, `#{status}` |
| A Map named `query` | `#{query.keyName}` matching an actual key in the Map |

Renaming a Java variable does not necessarily change the name declared with `@Param`. Conversely, adding `@Param` to a POJO can change the required prefix. When refactoring, check the Mapper signature, Provider signature, and placeholders together.

## 5. Local Variables in a Provider Do Not Automatically Become SQL Parameters

The following example creates a local Java value:

```java
String normalizedEmail = query.getEmail().trim().toLowerCase(java.util.Locale.ROOT);
```

However, writing `#{normalizedEmail}` in SQL does not give MyBatis access to that local variable. Binding does not read stack variables of the Provider method.

If a normalized value is needed, place it in the parameter object before calling the Mapper:

```text
Request
   -> Business validation and normalization
   -> UserSearch containing normalized email
   -> Mapper
   -> Provider only chooses SQL structure
```

Do not silently mutate the input object or insert arbitrary keys into a shared Map inside a Provider just to create new bound variables. Designs requiring extra parameters should use explicit, testable mechanisms; a Provider method returning `String` does not simultaneously return a new parameter Map in place of the Mapper arguments.

`ProviderContext` does not automatically become a `context` key in SQL either. It can help select fragments based on metadata, while request values must still travel through the Mapper parameter contract.

## 6. Complete Example: Optional Filter and ID List

Suppose `app_user` has `tenant_id`, `id`, and `status`. Search contract:

- Tenant is always required.
- `status == null`: do not add a status filter.
- `ids == null`: do not require filtering by an ID list.
- `ids` empty: requests an empty candidate set, so the result must be empty.
- `ids` non-empty: bind each ID individually.

### 6.1. Typed Input Keeping the List Stable

```java
package com.example.users;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class UserSearch {
    private final Long tenantId;
    private final String status;
    private final List<Long> ids;

    public UserSearch(Long tenantId, String status, List<Long> ids) {
        if (tenantId == null || tenantId <= 0) {
            throw new IllegalArgumentException("Tenant không hợp lệ");
        }
        this.tenantId = tenantId;
        this.status = status;

        if (ids == null) {
            this.ids = null;
        } else {
            List<Long> copy = new ArrayList<>(ids);
            for (Long id : copy) {
                if (id == null || id <= 0) {
                    throw new IllegalArgumentException("Danh sách id không hợp lệ");
                }
            }
            this.ids = Collections.unmodifiableList(copy);
        }
    }

    public Long getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public List<Long> getIds() { return ids; }
}
```

Copying the list prevents situations where the SQL structure is built for the list's size at one moment while binding sees a list modified externally.

### 6.2. Mapper

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface UserMapper {
    @SelectProvider(type = UserSqlProvider.class, method = "search")
    List<Long> search(@Param("query") UserSearch query);
}
```

### 6.3. Provider Preserving Placeholders

```java
package com.example.users;

import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.jdbc.SQL;

public final class UserSqlProvider {
    private UserSqlProvider() {}

    public static String search(@Param("query") UserSearch query) {
        Objects.requireNonNull(query, "Thiếu điều kiện tìm kiếm");

        SQL sql = new SQL()
                .SELECT("u.id")
                .FROM("app_user u")
                .WHERE("u.tenant_id = #{query.tenantId,jdbcType=BIGINT}");

        if (query.getStatus() != null) {
            sql.WHERE("u.status = #{query.status,jdbcType=VARCHAR}");
        }

        List<Long> ids = query.getIds();
        if (ids != null) {
            if (ids.isEmpty()) {
                sql.WHERE("1 = 0");
            } else {
                StringJoiner in = new StringJoiner(", ", "u.id IN (", ")");
                for (int i = 0; i < ids.size(); i++) {
                    in.add("#{query.ids[" + i + "],jdbcType=BIGINT}");
                }
                sql.WHERE(in.toString());
            }
        }

        sql.ORDER_BY("u.id ASC");
        return sql.toString();
    }
}
```

String concatenation inside the loop only constructs **indexed placeholder paths**. It does not insert the values of `ids.get(i)` into the SQL.

With tenant `10`, status `ACTIVE`, and list `[2, 7]`, the Provider produces output equivalent to:

```sql
SELECT u.id
FROM app_user u
WHERE u.tenant_id = #{query.tenantId,jdbcType=BIGINT}
  AND u.status = #{query.status,jdbcType=VARCHAR}
  AND u.id IN (
      #{query.ids[0],jdbcType=BIGINT},
      #{query.ids[1],jdbcType=BIGINT}
  )
ORDER BY u.id ASC
```

JDBC receives four bind positions: tenant, status, first ID, and second ID.

## 7. Do Not Bind an Entire List as a Single Scalar Value for IN

The following does not automatically expand a collection into multiple placeholders:

```java
sql.WHERE("u.id IN (#{query.ids})");
```

A Java collection is not inherently equivalent to a scalar list in SQL `IN` syntax. Depending on the database and data type, a dedicated array mechanism may exist, but it requires specific SQL/`TypeHandler` support and differs from standard `IN` expansion.

Nor should you convert the list into the string `"2,7"` and bind it to a single `?` expecting the database to interpret it as two numbers. That is still a single value, not two SQL syntax elements.

In the example, each element has an indexed placeholder. Another option is for the Provider to return a `<script>` using `<foreach>` when the `LanguageDriver` and project design fit. Whichever approach you choose, keep the correspondence between each placeholder and the bound data.

Very large lists are also constrained by bind parameter limits, statement length, and database optimizer capabilities. In such cases, evaluate batching, temporary tables, arrays, or another suitable strategy. Do not work around limits by dropping binding and concatenating all values into a string.

## 8. Null, jdbcType, and TypeHandler Retain Their Original Roles

Building SQL in Java does not remove placeholder options:

```java
sql.SET("note = #{command.note,jdbcType=VARCHAR}");
```

When `note` is null and the contract permits clearing the note, MyBatis still has the JDBC type information to bind the null value properly. If `jdbcType` is omitted, null behavior also depends on settings such as `jdbcTypeForNull` and the driver.

`TypeHandler` continues to translate Java values into appropriate JDBC binding calls. You do not need to call `setString`, `setLong`, or manually serialize every value inside the Provider. How values are extracted, types are chosen, and handlers are invoked is shown in [DefaultParameterHandler](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/scripting/defaults/DefaultParameterHandler.html).

For custom types such as JSON or enums with specific storage rules, you can use registered handlers or specify `typeHandler` per project conventions. Java-generated SQL strings are not a reason to bypass handlers and concatenate an object's `toString()` into SQL.

Two questions must be distinguished:

1. Does the condition/column appear in the SQL?
2. If it appears, what value is bound and with what type?

For example, skipping a filter when `status` is null is completely different from generating `status IS NULL`. Similarly, omitting a column from `INSERT` to use its default differs from inserting SQL `NULL`.

## 9. Table Names, Column Names, and Sort Directions Are SQL Structure

You cannot replace every SQL element with a value placeholder:

```java
// Does not achieve table selection and sorting by a passed-in identifier.
return "SELECT id FROM #{tableName} ORDER BY #{sortColumn}";
```

Table names, column names, and `ASC`/`DESC` keywords belong to query structure. If dynamic selection is needed, map a set of valid choices to fixed fragments:

```java
switch (sort) {
    case EMAIL:
        sql.ORDER_BY("u.email ASC", "u.id ASC");
        break;
    case ID:
        sql.ORDER_BY("u.id ASC");
        break;
    default:
        throw new IllegalArgumentException("Cách sắp xếp chưa hỗ trợ");
}
```

This snippet assumes `sort` is a business enum with values `EMAIL` and `ID`. Filter data such as tenant, status, and email still use `#{...}`. Do not use `${...}` or raw string concatenation from requests just because placeholders cannot bind identifiers.

Keeping the set of structural fragments small and source-controlled makes the boundary between "dynamic SQL" and "arbitrary SQL" easier to audit.

## 10. Verifying BoundSql to Catch Lost Binding

Just printing the string returned by the Provider is not enough. Check after MyBatis has parsed placeholders, because bugs can reside in parameter paths or type mappings.

JUnit 5 example for the Mapper and Provider above:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.session.Configuration;
import org.junit.jupiter.api.Test;

class UserSqlBindingTest {
    @Test
    void keepsNamedBindingsForEveryValue() {
        Configuration configuration = new Configuration();
        configuration.addMapper(UserMapper.class);

        UserSearch query = new UserSearch(
                10L, "ACTIVE", Arrays.asList(2L, 7L));
        Map<String, Object> params = Collections.singletonMap("query", query);

        BoundSql boundSql = configuration.getMappedStatement(
                "com.example.users.UserMapper.search")
                .getBoundSql(params);

        List<String> properties = boundSql.getParameterMappings().stream()
                .map(ParameterMapping::getProperty)
                .collect(Collectors.toList());

        assertEquals(Arrays.asList(
                "query.tenantId",
                "query.status",
                "query.ids[0]",
                "query.ids[1]"), properties);
        assertFalse(boundSql.getSql().contains("#{"));
        assertFalse(boundSql.getSql().contains("ACTIVE"));
    }
}
```

This verification confirms every value still has a mapping and the status was not interpolated into SQL. It does not replace executing against a database to verify JDBC types, syntax, and results.

In this test, `params` is a Map simulating the exact root name `query` created by `@Param`. Passing a `UserSearch` directly into `getBoundSql` in this test may not mirror the actual Mapper call.

If using `<foreach>` or `<bind>`, `BoundSql` may contain additional parameters generated by the `LanguageDriver`. When diagnosing such a case, do not just look for the value in the root POJO and conclude binding is missing.

## 11. Key Integration Test Scenarios

| Scenario | What to Verify |
|---|---|
| String with single quote | Value is bound and query remains syntactically valid |
| String with SQL-like content | Handled as data, does not alter statement structure |
| Status null | No unintended status placeholder |
| ids null | No ID filter added per contract |
| ids empty | Returns empty set, does not widen query scope |
| ids with multiple elements | Each element has a properly typed binding |
| Two tenants with matching IDs | Tenant condition remains present and receives right value |
| Updating a value to null | Column receives SQL NULL per contract and driver |
| Renaming @Param | Tests catch mismatched placeholder paths |
| Input list mutated externally | Parameter object retains the stable set of values as designed |

Different symptoms point to different checks:

| Symptom | Possibilities to Examine |
|---|---|
| `Parameter ... not found` | Wrong root name, missing or extra `@Param` prefix |
| Unable to read nested property | Wrong getter/key, path, or collection index |
| Driver reports invalid parameter index | Quoted placeholder or hand-written `?` mismatching mapping |
| Error binding null | JDBC type, handler, configuration, and driver capabilities |
| SQL contains raw input value | Interpolation/concatenation in Provider or helper |
| SQL looks right but filters wrongly | Bound value, data type, or condition logic is wrong |

When reading logs, distinguish SQL containing placeholders from the list of bound values and types. A log that renders values for readability does not mean MyBatis executes via string concatenation; conversely, a Provider using a builder does not prove it is binding properly. Check actual mappings and runtime behavior.

The consistent rule is to let Java decide query shape, keep `#{...}` for data, and let MyBatis perform binding. When parameter paths, data types, and null rules remain intact, moving SQL from XML to Java does not alter the application's data-access contract.