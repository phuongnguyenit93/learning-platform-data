# Comparing Providers with Dynamic SQL XML and Direct Annotations

MyBatis lets you describe SQL in XML, place SQL directly in annotations, or use Provider methods to generate SQL. These three approaches mainly differ in where queries live and how SQL-building branches are expressed. They still rely on MyBatis's shared contracts: parameter names, binding, result mapping, statements, transactions, and JDBC execution.

There is no single best choice for every Mapper. A short query may be easiest to read with `@Select`; a long reporting query may fit XML; a group of queries needing shared Java logic may fit a Provider. Compare based on actual queries and maintenance workflows, not just a desire to avoid XML or write everything in Java.

## 1. Where do the three SQL placement styles differ?

| Declaration style | Where does SQL live? | How are SQL-building branches typically expressed? |
|---|---|---|
| Direct annotation | String inside `@Select`, `@Insert`, `@Update`, `@Delete` | Fixed SQL or dynamic tags inside `<script>` |
| Dynamic SQL XML | Mapper XML file | `<if>`, `<choose>`, `<where>`, `<set>`, `<foreach>`, and OGNL expressions |
| SQL Provider | Java method referenced by `@SelectProvider`, `@InsertProvider`, etc. | Java conditions, helpers, builders, or an appropriate SQL-building mechanism |

Two distinctions to keep in mind:

- **Direct annotations are not only for static SQL.** You can use `<script>` to write dynamic SQL tags inside annotations.
- **Providers do not require an SQL builder.** Any method returning `String` can already supply SQL; a builder is only a helper for organizing strings.

Dynamic tags and `<script>` usage are described in the [MyBatis Dynamic SQL documentation](https://mybatis.org/mybatis-3/dynamic-sql.html). The Provider mechanism is described in the [Java API documentation](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

## 2. Using the same problem for a fair comparison

Suppose the `app_user` table has `id`, `tenant_id`, `email`, and `status`. The use case finds user identifiers under this contract:

1. Always scope within a single tenant.
2. If `status` is non-null, filter by exact status.
3. If `email` is non-null, filter by exact email.
4. Return results in ascending order by `id`.

Shared parameter object:

```java
package com.example.users;

public final class UserSearch {
    private final Long tenantId;
    private final String status;
    private final String email;

    public UserSearch(Long tenantId, String status, String email) {
        if (tenantId == null || tenantId <= 0) {
            throw new IllegalArgumentException("Tenant không hợp lệ");
        }
        this.tenantId = tenantId;
        this.status = status;
        this.email = email;
    }

    public Long getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public String getEmail() { return email; }
}
```

The application layer requires `query` to be non-null before calling the Mapper. In the example, an empty string is a filter value, while null means no filter requested. If a product wants to treat empty strings as no filter, normalize input under a unified policy before choosing how to declare SQL.

Using `List<Long>` keeps the focus on SQL generation. When returning complex DTOs, result mapping needs to be evaluated as well in a later section.

The next three implementations are **alternatives** for the same `searchIds` method, not three definitions to register simultaneously for a single statement ID.

## 3. Direct annotations: concise while SQL stays small

For a fixed query filtering only by tenant, an annotation is very concise:

```java
@Select({
    "SELECT id FROM app_user",
    "WHERE tenant_id = #{tenantId}",
    "ORDER BY id"
})
List<Long> findIdsByTenant(@Param("tenantId") Long tenantId);
```

The SQL sits right next to the Java signature. Readers immediately see inputs, return types, and query conditions.

To support two optional filters, `<script>` can be used directly inside `@Select`:

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select({
        "<script>",
        "SELECT id FROM app_user",
        "<where>",
        "  tenant_id = #{query.tenantId}",
        "  <if test='query.status != null'>",
        "    AND status = #{query.status}",
        "  </if>",
        "  <if test='query.email != null'>",
        "    AND email = #{query.email}",
        "  </if>",
        "</where>",
        "ORDER BY id",
        "</script>"
    })
    List<Long> searchIds(@Param("query") UserSearch query);
}
```

The advantage of this option is needing no separate SQL file for small queries. However, as more branches are added, Java strings containing XML tags, quotes, and SQL fragments become harder to scan. With `<script>`, you also have to follow XML escaping rules for special characters in the corresponding content.

Java text blocks can reduce quote clutter when the project's Java version supports them. They do not eliminate the need to verify dynamic SQL expressions or placeholder names; those remain content parsed by MyBatis at runtime.

Direct annotations fit when placing SQL next to the method truly aids readability. Do not treat "fewer files" as the goal if an annotation grows long enough to obscure the Mapper contract.

## 4. Dynamic SQL XML: keeping queries and conditional branches in a separate resource

The Mapper only declares the signature and parameter names:

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    List<Long> searchIds(@Param("query") UserSearch query);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/mybatis-3-mapper.dtd">
<mapper namespace="com.example.users.UserMapper">
    <select id="searchIds" resultType="java.lang.Long">
        SELECT id
        FROM app_user
        <where>
            tenant_id = #{query.tenantId}
            <if test="query.status != null">
                AND status = #{query.status}
            </if>
            <if test="query.email != null">
                AND email = #{query.email}
            </if>
        </where>
        ORDER BY id
    </select>
</mapper>
```

The conditions match the annotation version, without sitting inside Java strings. For long queries, multiple joins, aggregations, or multi-branch `<choose>` blocks, this structure often helps SQL reviewers focus on the query itself.

XML also offers reuse tools like `<sql>` and `<include>`, plus a result map system suited for multi-level result structures. In return, you must keep namespace, statement ID, resource path, and XML loading configuration aligned with the Mapper.

XML does not automatically validate all Java-typed property names. Misspelling `query.stauts` is still a bug that must be caught by tooling or mapping verification. Simply moving from annotation strings to an XML file does not remove the testing step.

## 5. Provider: expressing SQL-building decisions in Java

Mapper:

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface UserMapper {
    @SelectProvider(type = UserSqlProvider.class, method = "searchIds")
    List<Long> searchIds(@Param("query") UserSearch query);
}
```

Provider using `org.apache.ibatis.jdbc.SQL`:

```java
package com.example.users;

import java.util.Objects;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.jdbc.SQL;

public final class UserSqlProvider {
    private UserSqlProvider() {}

    public static String searchIds(@Param("query") UserSearch query) {
        Objects.requireNonNull(query, "Thiếu điều kiện tìm kiếm");

        SQL sql = new SQL()
                .SELECT("id")
                .FROM("app_user")
                .WHERE("tenant_id = #{query.tenantId}");

        if (query.getStatus() != null) {
            sql.WHERE("status = #{query.status}");
        }
        if (query.getEmail() != null) {
            sql.WHERE("email = #{query.email}");
        }
        sql.ORDER_BY("id");
        return sql.toString();
    }
}
```

Null checks use ordinary Java getter calls. IDEs and the compiler can assist when refactoring `getStatus()` to a different API. SQL parts such as the `status` column name or the `#{query.status}` path remain strings, not fully verified by the Java compiler against schema and DTOs.

Providers fit when SQL generation needs Java helpers, controlled metadata, `ProviderContext`, or reuse across several queries with similar contracts. Do not turn a Provider into a class that calls the database itself, commits transactions, or performs extra side effects just to decide an SQL string.

The `SQL` class helps assemble query parts; it does not bind values itself and does not guarantee business validity. See the [SQL Builder documentation](https://mybatis.org/mybatis-3/statement-builders.html).

Create a local builder on each call. Never share a single mutable builder across all calls or multiple threads.

## 6. SQL output should be equivalent regardless of declaration source

With the input:

```java
UserSearch query = new UserSearch(10L, "ACTIVE", "an@example.test");
```

All three approaches must generate a statement with the meaning:

```sql
SELECT id
FROM app_user
WHERE tenant_id = ?
  AND status = ?
  AND email = ?
ORDER BY id;
```

Whitespace, parentheses, or formatting may vary. What to compare is the set of conditions, matching binding order/names, and query results—not merely character-for-character string equality.

If both `status` and `email` are null, all three must still preserve:

```sql
WHERE tenant_id = ?
```

A missing field in any option must never accidentally widen the query to other tenants. Declaration format does not replace the data-scope contract.

All three styles should use `#{...}` to bind values. A Provider concatenating email directly into strings does not become valid just because the code is in Java; XML or annotations using `${...}` with uncontrolled data are not automatically safe either.

## 7. Evaluation matrix by maintenance needs

| Criterion | Direct annotation | Dynamic SQL XML | Provider |
|---|---|---|---|
| Short static query | Very concise, right next to method | Adds a separate resource | Adds a class that may be unnecessary |
| Many conditional branches | Possible via `<script>`, easily grows long | Tag structure is easy to scan | Java conditions, needs clear helper organization |
| Long reporting SQL | Annotation string easily hides signature | Often convenient for reading the entire query | Can become fragmented across many builders/snippets |
| SQL-building logic using Java APIs | Direct strings are limited | Dynamic expressions and XML fragments | Convenient when Java logic adds real value |
| Fragment reuse | Limited to string/helper organization | `<sql>` and `<include>` | Java helpers/methods/builders |
| Multi-level result mapping | Annotations or result map reference | Clear result map structure with rich expressiveness | Does not solve mapping itself; uses corresponding MyBatis tools |
| Refactoring getters in branches | Expressions are strings | Expressions are strings | Java getter calls are compiler-assisted |
| Refactoring column/placeholder names | Still needs verification | Still needs verification | Still needs verification if SQL is written as strings |
| Packaging resources | Class containing annotations | Must package/load XML properly | Classes containing Mapper and Provider |
| Ease of reviewing SQL standalone | Good for short queries | Good for long, centralized queries | Depends on how scattered SQL generation logic is |

This table is a selection guide, not an absolute ranking. A team familiar with XML and a team with many Provider helpers will have different maintenance costs for the same query.

## 8. Provider is not synonymous with MyBatis Dynamic SQL

Three names are easily conflated:

| Name | Meaning |
|---|---|
| MyBatis SQL Provider | Mechanism for calling a method to obtain SQL |
| `org.apache.ibatis.jdbc.SQL` | String-based SQL builder in MyBatis core |
| MyBatis Dynamic SQL | Separate library with a DSL, table/column models, and statement/parameter generation |

Providers in this lesson use the core builder and string placeholders. Do not call it a complete type-safe solution for column or property names.

MyBatis Dynamic SQL is a separate library that integrates with MyBatis and offers a different way to model queries. If you want a DSL with table/column models, evaluate that library within its own scope; do not assume every project using `@SelectProvider` is already using it. See the [MyBatis Dynamic SQL introduction](https://mybatis.org/mybatis-dynamic-sql/docs/introduction.html).

Making this distinction prevents choosing Providers under the expectation that the Java compiler will catch all SQL errors.

## 9. SQL generation and result mapping are two separate decisions

A query using `@Select` or `@SelectProvider` can reference an XML result map via `@ResultMap`. You do not have to describe the entire object graph with annotations just because the SQL is written in Java.

Conceptual example:

```java
@SelectProvider(type = ReportSqlProvider.class, method = "report")
@ResultMap("com.example.reports.ReportMapper.reportRowMap")
List<ReportRow> report(@Param("filter") ReportFilter filter);
```

The requirement is that the result map is already loaded into the right `Configuration` and the returned SQL columns match the mapping. This referencing feature is described in the [@ResultMap documentation](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

Thus, you can choose a Provider to organize SQL generation logic and XML to describe complex result structures. You can also use annotations for small queries and XML for other methods in the same Mapper.

Keep the boundary clear: never define both annotation/Provider SQL and an XML statement for the same method with the same ID. Mixing complementary roles is valid, unlike declaring two competing statements.

## 10. Business decisions do not change with format

### Null values and unsent fields

In the search example, null means do not filter. For a PATCH operation, null may mean clear the value, while an omitted field means do not modify. XML, `<script>` in annotations, and Providers all need inputs capable of distinguishing those states.

Choosing a Provider does not magically fix a DTO that has already lost track of whether a field was sent. Conversely, XML does not have to skip every null column; conditions can check presence flags or another model.

### Empty lists

XML and annotation scripts can use `<foreach>`; Providers can generate structured placeholders or use suitable utilities. Either way, you still must decide whether an empty list means an empty result, an input error, or no filter applied.

Never let a `DELETE WHERE id IN (...)` operation turn into an unfiltered `DELETE` because the list has no elements.

### Write scope and concurrency

Updating by tenant, identifier, and version requires those conditions in the SQL across every option. A field named `version` in a DTO does not automatically make MyBatis add optimistic locking.

### Transactions, caching, and batching

All three declaration styles use MyBatis's execution infrastructure. Providers do not auto-commit; XML does not create a separate transaction; annotations do not make operations more atomic. Manage `SqlSession` or Spring's transaction manager according to the use case.

Dynamic SQL generating many statement shapes can affect statement reuse or batching. This depends on the actual SQL, not just the label "Provider" or "XML".

## 11. Comparing performance via actual SQL and configuration

Do not conclude Providers are faster than XML because "Java is compiled", or that XML is faster than Providers because "there is no extra method call". There are multiple layers of cost:

```text
Build/evaluate dynamic SQL
    -> Build BoundSql and parameter mappings
    -> Acquire connection / prepare statement
    -> Database executes
    -> Transfer data and map results
```

If the SQL sent to the database, parameters, and environment are equivalent, the declaration format is not something the database optimizer sees to pick a different execution plan. However, application-side SQL-building cost, statement configuration, cache usage, and the actual generated SQL may differ.

A useful evaluation order:

1. Inspect the final SQL and representative binding values/types.
2. Check the execution plan, indexes, rows scanned, and returned data.
3. Count queries, especially with associations and N+1 issues.
4. Check transactions, connection pool, timeouts, and fetch size.
5. Measure SQL generation separately only when there is evidence it represents a significant cost.

A Provider query adding an unnecessary join and an XML query missing an index both fail because of SQL, not because of where the SQL sits. Measure using the same input contract and dataset for a meaningful comparison.

## 12. Verifying equivalence before switching declaration styles

Sample data:

| id | tenant_id | status | email |
|---|---|---|---|
| 1 | 10 | ACTIVE | an@example.test |
| 2 | 10 | DISABLED | binh@example.test |
| 3 | 20 | ACTIVE | an@example.test |
| 4 | 10 | ACTIVE | tram@example.test |

For tenant `10`, all three options must preserve these results:

| status | email | Expected IDs |
|---|---|---|
| null | null | `1, 2, 4` |
| ACTIVE | null | `1, 4` |
| null | an@example.test | `1` |
| ACTIVE | binh@example.test | Empty list |

Record `3` helps detect queries that forgot the tenant condition. Do not test only single-tenant data and conclude the declaration styles are equivalent.

You can inspect generated SQL via `MappedStatement.getBoundSql(...)`, provided the test parameter structure matches `@Param` names—here an object under key `query`. A test calling the Provider method directly does not catch all binding mismatches between Mapper and SQL.

Integration tests should verify returned data, ordering, and null/empty cases. For write queries, also verify row counts, generated keys, and rollbacks. Mock Mappers do not execute XML, annotation SQL, or Providers, so they cannot protect these contracts.

When migrating between declaration styles, migrate everything completely:

- Parameter names and property prefixes.
- Result maps, column aliases, and constructor mappings.
- `timeout`, `fetchSize`, `useCache`, `flushCache`, or related options.
- Generated keys or `selectKey` if present.
- Dynamic SQL, mandatory conditions, and database variants.

Remove the old statement source in the same change to avoid duplicate IDs. Do not merely move the visible SQL string and leave execution options on the old side expecting them to merge automatically.

## 13. Choosing by specific situation

| Situation | Reasonable starting point |
|---|---|
| Reading a single value by key, a few lines of SQL | Direct annotation |
| A few simple filters, team wants SQL alongside Mapper | Annotation with `<script>` if still easy to read |
| Reports with many joins, subqueries, and deep mapping | XML, cleanly separating fragments/result maps |
| A group of queries needing Java helpers to pick columns or conditions | Provider with typed inputs and controlled fragments |
| Need SQL decisions based on Mapper metadata or database ID | ProviderContext or statement variants, depending on degree of difference |
| Need a DSL with table/column models to build queries via API | Evaluate MyBatis Dynamic SQL separately |
| Project already has consistent conventions and queries are not hard to maintain | Keep existing conventions if there is no clear benefit to switching |

There is no need to convert an entire project to one style just because a query appears that fits a Provider. A simple convention like "short queries use annotations, reports use XML, reusable SQL-building logic goes into Providers" can work well if the team applies it consistently and documents exceptions.

A good choice is one that helps maintainers clearly see the SQL, bound data, and scope conditions. When those three contracts are preserved, Providers, dynamic SQL XML, and direct annotations can all serve the goal of writing SQL explicitly and mapping data consistently in MyBatis.
