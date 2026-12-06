# Using ProviderContext to Access Mapper Context

An SQL Provider method can be shared across multiple Mapper methods. When you need to know which Mapper is using the Provider, what metadata the Mapper method carries, or which database ID the configuration uses, MyBatis provides `ProviderContext`.

`ProviderContext` adds declarative context to SQL-generation logic. It does not replace business arguments such as `tenantId`, is not a `SqlSession`, and does not hold a connection or transaction for the Provider to execute queries itself. An effective way to use it is to combine stable metadata from the context with input values bound via `#{...}`.

## 1. Three pieces of information ProviderContext provides

Import the right class:

```java
import org.apache.ibatis.builder.annotation.ProviderContext;
```

The API has three main methods:

| Method | Value returned | Purpose |
|---|---|---|
| `getMapperType()` | `Class<?>` of the Mapper interface | Read Mapper-level metadata, build source names for diagnostics |
| `getMapperMethod()` | `java.lang.reflect.Method` of the Mapper method | Read declared name, annotations, parameter types, or return type |
| `getDatabaseId()` | Database ID from MyBatis configuration | Select an SQL variant designed for the target database |

`ProviderContext` has been available since MyBatis 3.4.5; `getDatabaseId()` since 3.5.1. See the [ProviderContext API](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/builder/annotation/ProviderContext.html).

Mapper example:

```java
public interface UserCountMapper {
    @SelectProvider(type = UserCountSqlProvider.class, method = "countUsers")
    long countActive(@Param("tenantId") Long tenantId);
}
```

In the Provider serving that method:

```text
context.getMapperType()             -> UserCountMapper.class
context.getMapperMethod().getName() -> "countActive"
```

The name `countUsers` in the annotation is the **Provider** method name, not the value of `getMapperMethod().getName()`. Likewise, `getMapperType()` does not return `UserCountSqlProvider.class`.

## 2. MyBatis passes context to the Provider, not the Mapper call

A Provider signature can receive context like this:

```java
public static String provideSql(ProviderContext context) {
    return "SELECT COUNT(*) FROM app_user";
}
```

Or combine business values with context:

```java
public static String provideSql(
        @Param("tenantId") Long tenantId,
        ProviderContext context) {
    // Validate tenantId and use metadata from context.
    return "SELECT COUNT(*) FROM app_user WHERE tenant_id = #{tenantId}";
}
```

MyBatis recognizes a parameter of type `ProviderContext` and supplies its value. Callers only pass the arguments declared by the Mapper:

```java
long count = userCountMapper.countActive(10L);
```

Do not add `ProviderContext` to the Mapper method forcing the service to construct and pass it. This is a special argument for the Provider method. Application code also normally does not instantiate the context directly; its constructors are not a public API intended for that usage.

The position of context in the Provider parameter list does not have to be last, though only declare one `ProviderContext` in a Provider method. Placing it last is a readable convention that separates it from data arguments.

There is no need to put `@Param` on the context. `@Param` annotations for data must match names between Mapper and Provider when using name-based parameter selection. The rules for resolving context and extracting other arguments are shown in [ProviderSqlSource](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/builder/annotation/ProviderSqlSource.html).

## 3. Example: two Mapper methods sharing one Provider

Suppose the `app_user` table has columns:

```text
tenant_id  BIGINT
id         BIGINT
status     VARCHAR
```

A tenant can count all users or only active users. Both methods share the SQL Provider, while the filtering policy is declared via an annotation on the Mapper method.

### 3.1. Defining the metadata annotation

```java
package com.example.users;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface UserCountPolicy {
    boolean activeOnly();
}
```

`RetentionPolicy.RUNTIME` is required because the Provider reads the annotation via reflection at runtime. The annotation only takes effect because the application's Provider explicitly handles it; MyBatis does not automatically understand the business meaning of `UserCountPolicy`.

### 3.2. Declaring the Mapper

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface UserCountMapper {
    @UserCountPolicy(activeOnly = false)
    @SelectProvider(type = UserCountSqlProvider.class, method = "countUsers")
    long countAll(@Param("tenantId") Long tenantId);

    @UserCountPolicy(activeOnly = true)
    @SelectProvider(type = UserCountSqlProvider.class, method = "countUsers")
    long countActive(@Param("tenantId") Long tenantId);
}
```

The two methods still have two separate mapped statements, based on Mapper name and method name. Sharing a Provider method does not make them the same statement ID.

### 3.3. Reading the annotation via ProviderContext

```java
package com.example.users;

import java.lang.reflect.Method;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.builder.annotation.ProviderContext;
import org.apache.ibatis.jdbc.SQL;

public final class UserCountSqlProvider {
    private UserCountSqlProvider() {}

    public static String countUsers(
            @Param("tenantId") Long tenantId,
            ProviderContext context) {
        Method mapperMethod = context.getMapperMethod();
        String origin = context.getMapperType().getName()
                + "." + mapperMethod.getName();

        UserCountPolicy policy = mapperMethod.getAnnotation(UserCountPolicy.class);
        if (policy == null) {
            throw new IllegalStateException("Thiếu UserCountPolicy tại " + origin);
        }
        if (tenantId == null || tenantId <= 0) {
            throw new IllegalArgumentException("Tenant không hợp lệ tại " + origin);
        }

        SQL sql = new SQL()
                .SELECT("COUNT(*)")
                .FROM("app_user")
                .WHERE("tenant_id = #{tenantId}");

        if (policy.activeOnly()) {
            sql.WHERE("status = 'ACTIVE'");
        }
        return sql.toString();
    }
}
```

The Provider uses context in two ways:

- `getMapperMethod()` looks up the policy of the method currently using the Provider.
- `getMapperType()` helps pinpoint the declaration site when configuration or input is invalid.

`ACTIVE` is a business constant controlled by source code. The `tenantId` value stays in a placeholder and is not concatenated directly into the SQL string.

If the policy annotation is missing, the Provider fails instead of silently falling back to a broader query. A default policy could also be designed differently, but it should be explicitly documented and verified.

## 4. Observing the generated SQL output

When calling:

```java
long all = mapper.countAll(10L);
long active = mapper.countActive(10L);
```

The SQL after binding has an equivalent form:

```sql
-- countAll
SELECT COUNT(*)
FROM app_user
WHERE tenant_id = ?;

-- countActive
SELECT COUNT(*)
FROM app_user
WHERE tenant_id = ?
  AND status = 'ACTIVE';
```

The tenant condition is always present. Context only drives the declared policy branch; it never drops the data-scope condition.

If `countActive` is renamed to `countEnabledUsers` while keeping the policy annotation, the filtering logic remains explicit. This is a benefit of explicit metadata compared to a Provider inferring behavior via string rules such as "if the name starts with `countActive`, add the condition".

You do not need to create custom annotations for every Provider. If two queries differ significantly, two Provider methods with distinct names can be easier to read. Context is useful when there is genuine shared logic and metadata clarifies the differences.

## 5. Business arguments do not live inside ProviderContext

`getMapperMethod()` returns the reflection object describing the method. It does not return the argument values of the current call.

For example:

```java
context.getMapperMethod().getParameterTypes();
```

can tell you the method declares a `Long` parameter, but not whether the current value is `10L` or `20L`. To get that value, the Provider accepts `tenantId` as in the example.

Likewise, context does not provide:

- The current `SqlSession` or JDBC `Connection` object.
- Transaction commit/rollback state.
- The logged-in user or HTTP request.
- A list of all normalized input values.
- Automatic tenant access authorization checks.

The Provider should focus on building SQL. The service is responsible for validating business context, checking permissions, and orchestrating transactions. Context is Mapper and configuration metadata, not a request-state container.

Another mistake is writing `#{context.databaseId}` in SQL after accepting context in the Provider. Context is not automatically added to the Mapper's SQL parameter namespace. Use it in Java to select fragments; placeholders only access data actually supplied by the Mapper's parameter structure.

## 6. Using getDatabaseId to select SQL variants

`getDatabaseId()` returns the database ID configured in MyBatis, not a function that auto-probes the database name on every Provider call.

Abbreviated XML configuration snippet inside `<configuration>`:

```xml
<databaseIdProvider type="DB_VENDOR">
    <property name="PostgreSQL" value="postgresql"/>
    <property name="MySQL" value="mysql"/>
    <property name="SQL Server" value="sqlserver"/>
</databaseIdProvider>
```

The values `postgresql`, `mysql`, and `sqlserver` are a contract chosen by configuration. Do not assume the database ID is always lowercase or always equals the JDBC product name. When unconfigured or when no value matches, context may return `null`. See the [databaseIdProvider documentation](https://mybatis.org/mybatis-3/configuration.html#databaseIdProvider).

Extended example needing a page of user identifiers. Add this method to an appropriate Mapper, with imports `List`, `Param`, and `SelectProvider`:

```java
@SelectProvider(type = UserPagingSqlProvider.class, method = "pageIds")
List<Long> pageIds(
        @Param("tenantId") Long tenantId,
        @Param("limit") Integer limit,
        @Param("offset") Long offset);
```

Provider:

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.builder.annotation.ProviderContext;

public final class UserPagingSqlProvider {
    private UserPagingSqlProvider() {}

    public static String pageIds(
            @Param("tenantId") Long tenantId,
            @Param("limit") Integer limit,
            @Param("offset") Long offset,
            ProviderContext context) {
        if (tenantId == null || tenantId <= 0
                || limit == null || limit <= 0 || limit > 200
                || offset == null || offset < 0) {
            throw new IllegalArgumentException("Tham số phân trang không hợp lệ");
        }

        String base = "SELECT id FROM app_user "
                + "WHERE tenant_id = #{tenantId} ORDER BY id";
        String databaseId = context.getDatabaseId();

        if ("postgresql".equals(databaseId) || "mysql".equals(databaseId)) {
            return base + " LIMIT #{limit} OFFSET #{offset}";
        }
        if ("sqlserver".equals(databaseId)) {
            return base + " OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY";
        }
        throw new IllegalStateException("Database ID chưa được hỗ trợ: " + databaseId);
    }
}
```

Here, database ID selects among fixed fragments. `limit` and `offset` are still bound via placeholders; the Provider does not concatenate them into SQL.

The SQL Server branch uses `OFFSET ... FETCH` syntax paired with `ORDER BY`; see the [SQL Server ORDER BY documentation](https://learn.microsoft.com/en-us/sql/t-sql/queries/select-order-by-clause-transact-sql). The example assumes `id` has a unique ordering within a tenant. Multi-page pagination over mutating data still requires an appropriate consistency policy; context does not solve rows appearing or disappearing across pages.

The Provider actively rejects unsupported database IDs instead of picking a default syntax that might fail or behave wrongly in another environment. For single-database projects, simpler dedicated SQL can be used without this branching.

## 7. Distinguishing databaseId in context vs. databaseId on annotations

The two mechanisms are related but serve two roles:

| Mechanism | Purpose |
|---|---|
| `databaseId` on annotation/statement | Selects the matching statement definition when building configuration |
| `context.getDatabaseId()` in Provider | Tells the already-selected method the configuration's database ID for generating SQL |

You do not need to configure both for every query. You can choose a shared Provider and branch on context as in the pagination example; or you can declare separate statement definitions per database when that is easier to maintain.

Do not use database ID as a tenant ID or business environment identifier. It does not return the database user name, current schema being queried, or current request label.

With multiple datasources, context is tied to the `Configuration` holding the mapped statement. If a single datasource routes across multiple database types, do not assume database ID updates automatically per request. Design factories/configurations and routing strategies compatible with the actual dialects.

## 8. getMapperType and getMapperMethod in inheritance hierarchies

A Mapper can inherit methods from another interface. In that case:

```java
context.getMapperType()
context.getMapperMethod().getDeclaringClass()
```

are not necessarily the same `Class`.

`getMapperType()` describes the Mapper interface bound to the Provider in configuration; `getDeclaringClass()` describes where the `Method` object is declared. When reading interface-level custom annotations, decide clearly whether to read from the concrete Mapper or from the declaring interface.

Also do not assume all annotations are automatically inherited across interface layers or overridden methods. For instance, `UserCountPolicy` placed on a method must be looked up on the exact `Method` supplied by context. If a sub-interface overrides the method and omits the required metadata, the Provider must have an explicit policy: reject, look up the original declaration explicitly, or require re-declaration.

When using reflection, you can read annotations, return types, and declared parameter types. Inferring a general-purpose SQL system from complex generics or multi-level inheritance requires separate verification; `Method` does not automatically resolve all generic type substitutions into concrete types.

## 9. Context is not ProviderMethodResolver

`ProviderMethodResolver` is the mechanism that helps MyBatis select the Provider method when `method` is not explicitly specified. `ProviderContext` is contextual data that can be used during that resolution or passed into the Provider method.

In the main example, the method is already specified explicitly:

```java
@SelectProvider(type = UserCountSqlProvider.class, method = "countUsers")
```

You do not need to implement a resolver just to receive context. The Provider can accept context directly in the `countUsers` signature.

Two points in time must also be distinguished: selecting the Provider method belongs to mapping construction, whereas SQL-building logic handles Mapper call arguments when obtaining SQL for execution. Do not put user- or request-dependent rules into method selection at configuration time.

Do not overload the same Provider method name expecting MyBatis to pick one like the Java compiler at a direct call. Using explicit names or a well-designed resolver makes method selection easier to test.

## 10. Keep context-driven logic small and predictable

Appropriate uses:

- Reading policy annotations declared in source code.
- Selecting fragments for a finite set of database IDs.
- Producing origin information such as Mapper/method names in configuration error messages.
- Using shared metadata to reduce repetitive SQL generation across Mappers with similar contracts.

Things to avoid:

- Turning every method name into an ad-hoc query DSL that is hard to control.
- Taking arbitrary table/column names from requests and inserting them directly into SQL.
- Putting connections, transactions, or auxiliary queries inside the Provider.
- Keeping context or builders from a prior call in shared fields.
- Falling back to broader-scoped SQL when a required annotation or parameter is missing.

A local `SQL` builder per call is a simple way to avoid sharing mutable state. If measurements show reflection needs metadata caching, the cache key must include the factors that actually govern decisions, such as Mapper type, Method, and database ID where relevant. Never cache SQL containing interpolated request values.

Do not optimize with premature caching in small examples. Clarity of policy and binding contracts is usually more important than eliminating a reflection call before proving its cost.

## 11. Verifying context through real mapping

Because context is created and passed by MyBatis, a useful verification technique is building a `Configuration`, registering the Mapper, and requesting `BoundSql`. JUnit 5 example for the counting Mapper above:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Collections;
import java.util.Map;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.session.Configuration;
import org.junit.jupiter.api.Test;

class UserCountProviderTest {
    @Test
    void usesPolicyOfEachMapperMethod() {
        Configuration configuration = new Configuration();
        configuration.addMapper(UserCountMapper.class);
        Map<String, Object> params = Collections.singletonMap("tenantId", 10L);

        BoundSql allSql = configuration.getMappedStatement(
                "com.example.users.UserCountMapper.countAll")
                .getBoundSql(params);
        BoundSql activeSql = configuration.getMappedStatement(
                "com.example.users.UserCountMapper.countActive")
                .getBoundSql(params);

        assertFalse(allSql.getSql().contains("status = 'ACTIVE'"));
        assertTrue(activeSql.getSql().contains("status = 'ACTIVE'"));
        assertEquals("tenantId",
                activeSql.getParameterMappings().get(0).getProperty());
        assertEquals(1, activeSql.getParameterMappings().size());
    }
}
```

This verification lets MyBatis build context itself, pick the right Provider method, and parse placeholders. It avoids calling a non-public constructor of `ProviderContext` and does more than just check annotation presence.

For dialect logic, you can set `configuration.setDatabaseId("postgresql")` or the value under test **before registering the Mapper** to verify the SQL generated for that configuration. This verifies mapping logic; it does not prove database ID detection from the datasource is configured properly.

Integration tests against the target database are still needed for syntax, return values, and driver binding behavior. A valid `BoundSql` does not guarantee the database supports the generated statement.

Scenarios to verify:

| Scenario | Expected outcome |
|---|---|
| Two Mapper methods sharing a Provider | Each method applies its own metadata |
| Missing required annotation | Clear error citing Mapper/method origin |
| Invalid tenant | Does not generate a broader-scoped query |
| Supported database ID | Selects the right dialect fragment |
| Null or unsupported database ID | Handled according to documented policy |
| Provider parameter renamed | `@Param` still matches or test catches the mismatch |
| Mapper inherits or overrides method | Metadata is read per chosen rule |
| Concurrent calls | No mixing of builders or data across calls |

`ProviderContext` is most useful when a Provider needs to understand the contract of the Mapper using it. Use context to read metadata and select SQL structure, use Mapper arguments to pass data, and let MyBatis perform binding. That boundary keeps Provider logic clear and aligns with explicitly writing SQL in Java applications.
