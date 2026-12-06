# Passing Parameters to Provider Methods

In MyBatis, a Mapper method receives data from the application, while the provider method uses that data to decide the SQL shape. After the provider returns a string, MyBatis proceeds to resolve placeholders and bind values using JDBC.

These two steps share the same input data but have different contracts. The provider can receive a JavaBean, a parameter map, or arguments resolved by name. Placeholders in the SQL must still follow the Mapper's parameter structure and do not automatically change based on local variable names inside the provider.

This lesson uses `@SelectProvider` for illustration. The same naming and data-passing principles apply to write-operation providers as well.

## 1. Distinguishing three places where parameter names appear

Consider the mapper:

```java
List<AccountRow> search(
        @Param("filter") AccountFilter filter,
        @Param("limit") int limit);
```

There are three levels to keep separate:

| Level | Example | Role |
| --- | --- | --- |
| Mapper parameter | `@Param("filter")` | Defines the name MyBatis exposes in the parameter object |
| Provider parameter | `@Param("filter") AccountFilter criteria` | Directs which value to extract and pass into the provider argument |
| SQL placeholder | `#{filter.status}` | Path MyBatis uses to look up the value to bind for JDBC |

The Java variable name `criteria` in the provider does not automatically create a new parameter key named `criteria` for SQL.

```mermaid
flowchart LR
    A[Mapper receives filter and limit] --> B[MyBatis parameter object]
    B --> C[Provider reads or receives values]
    C --> D[Returns SQL with placeholders]
    B --> E[MyBatis resolves placeholders]
    D --> E
    E --> F[Bind values and execute JDBC]
```

Understanding the Mapper's parameter structure first, and then choosing the provider signature, avoids most parameter-not-found errors.

## 2. Models used in the examples

The `app_account` table has columns `id`, `email`, `status`. Examples with `LIMIT` use syntax like PostgreSQL; adjust pagination for other dialects.

Criteria object:

```java
package com.example.account;

public final class AccountFilter {
    private final String status;
    private final String email;

    public AccountFilter(String status, String email) {
        this.status = status;
        this.email = email;
    }

    public String getStatus() {
        return status;
    }

    public String getEmail() {
        return email;
    }
}
```

Convention for this lesson: `null` in a property means the corresponding filter is not applied. The filter object itself must still exist.

Flat result type:

```java
package com.example.account;

public class AccountRow {
    private Long id;
    private String email;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

Columns `id` and `email` match the property names so mapping does not distract from parameter handling. With different rules, `@Results` or `@ResultMap` can be added independently of how parameters are passed to the provider.

## 3. A single JavaBean without @Param

The Mapper accepts only one object and does not name it with `@Param`:

```java
@SelectProvider(type = AccountSqlProvider.class,
                method = "findWithDirectFilter")
List<AccountRow> findWithDirectFilter(AccountFilter filter);
```

The provider can receive that object directly:

```java
public static String findWithDirectFilter(AccountFilter filter) {
    java.util.Objects.requireNonNull(filter, "filter");

    org.apache.ibatis.jdbc.SQL sql = new org.apache.ibatis.jdbc.SQL()
            .SELECT("id, email")
            .FROM("app_account");

    if (filter.getStatus() != null) {
        sql.WHERE("status = #{status}");
    }
    if (filter.getEmail() != null) {
        sql.WHERE("email = #{email}");
    }
    sql.ORDER_BY("id");
    return sql.toString();
}
```

The placeholders are `#{status}` and `#{email}` because the root parameter is `AccountFilter`, not a map with a `filter` key.

The parameter variable name `filter` on the Java signature does not automatically create a wrapper. Writing `#{filter.status}` in this case may cause an error because MyBatis tries to look up a `filter` property inside `AccountFilter`.

This point often causes confusion when switching from one parameter to multiple parameters. Simply adding `@Param("filter")` or adding other arguments requires reviewing the parameter structure; do not just edit the provider signature while keeping all placeholders unchanged out of habit.

## 4. Multiple named parameters: receiving a Map explicitly

For a mapper with multiple arguments, `@Param` creates a stable naming contract:

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface AccountMapper {

    @SelectProvider(type = AccountSqlProvider.class, method = "search")
    List<AccountRow> search(
            @Param("filter") AccountFilter filter,
            @Param("limit") int limit);
}
```

Provider receiving a map:

```java
package com.example.account;

import java.util.Map;
import java.util.Objects;
import org.apache.ibatis.jdbc.SQL;

public final class AccountSqlProvider {
    private AccountSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        AccountFilter filter = (AccountFilter) parameters.get("filter");
        Integer limit = (Integer) parameters.get("limit");
        return buildNamedFilterSql(filter, limit);
    }

    private static String buildNamedFilterSql(
            AccountFilter filter, Integer limit) {
        Objects.requireNonNull(filter, "filter");
        if (limit == null || limit < 1 || limit > 200) {
            throw new IllegalArgumentException("limit must be between 1 and 200");
        }

        SQL sql = new SQL()
                .SELECT("id, email")
                .FROM("app_account");

        if (filter.getStatus() != null) {
            sql.WHERE("status = #{filter.status}");
        }
        if (filter.getEmail() != null) {
            sql.WHERE("email = #{filter.email}");
        }
        sql.ORDER_BY("id");
        return sql.toString() + " LIMIT #{limit}";
    }
}
```

Picture the parameter map as having named entries:

```text
filter -> AccountFilter(...)
limit  -> Integer(...)
```

MyBatis may expose additional generic names, but application code should rely on the names declared with `@Param`.

A primitive `int` from the mapper is boxed into `Integer` when placed in the map. Use a cast matching the signature contract. Do not assume every numeric value in the map is a `Long` or can be cast freely across wrapper types.

### Reading a child object vs. reading a flat key

Proper approach:

```java
AccountFilter filter = (AccountFilter) parameters.get("filter");
String status = filter.getStatus();
```

Do not treat a property path as a built-in map key:

```java
Object status = parameters.get("filter.status");
```

The map does not automatically contain an entry named `filter.status`. MyBatis's parameter object can also throw an error when accessing a non-existent key, rather than always returning `null` like a regular `HashMap`.

Conversely, the placeholder `#{filter.status}` is a property-access expression resolved by MyBatis. It does not require the map to have a literal key `filter.status`.

## 5. Provider receiving individual parameters via @Param

If you prefer not to cast from a map, the provider can declare matching named arguments. Use a differently named provider method to avoid creating ambiguous overloads:

```java
@SelectProvider(type = AccountSqlProvider.class, method = "searchTyped")
List<AccountRow> searchTyped(
        @Param("filter") AccountFilter filter,
        @Param("limit") int limit);
```

Add the following method to the provider above:

```java
public static String searchTyped(
        @Param("limit") int pageSize,
        @Param("filter") AccountFilter criteria) {
    return buildNamedFilterSql(criteria, pageSize);
}
```

Import `org.apache.ibatis.annotations.Param` in the provider class.

The example intentionally swaps order and local variable names:

- `@Param("limit")` retrieves the value named `limit`, even though the Java variable is named `pageSize`.
- `@Param("filter")` retrieves the object named `filter`, even though the Java variable is named `criteria`.
- The returned SQL still uses `#{filter.status}`, `#{filter.email}`, and `#{limit}`.

Do not change placeholders to `#{criteria.status}` or `#{pageSize}` just because the provider uses those variable names. When MyBatis binds the SQL, the root parameter structure is still defined by the mapper.

### Role of @Param in both positions

| Annotation placement | Meaning |
| --- | --- |
| On Mapper parameter | Creates the parameter name exposed to the statement |
| On provider parameter | Selects the value by name to invoke the provider method |

Both annotations have the same type but participate in two different steps. The provider does not rename the input object for the statement just because it renames its own argument.

To keep method signatures clear and working consistently across build configurations, use explicit names rather than relying on preserving Java parameter names via `-parameters`.

## 6. Adding @Param to a single object also changes paths

Consider a version with a single argument that is named:

```java
@SelectProvider(type = AccountSqlProvider.class, method = "findNamedFilter")
List<AccountRow> findNamedFilter(@Param("filter") AccountFilter filter);
```

Now the parameter is wrapped under the name `filter`. A provider taking a map can read `parameters.get("filter")`, and the SQL must use:

```sql
WHERE status = #{filter.status}
```

That differs from the single unnamed JavaBean example in section 3, which used `#{status}`.

If the provider takes the resolved named argument directly, the signature can be:

```java
public static String findNamedFilter(
        @Param("filter") AccountFilter criteria) {
    java.util.Objects.requireNonNull(criteria, "filter");
    return "SELECT id, email FROM app_account"
            + " WHERE status = #{filter.status} ORDER BY id";
}
```

This example always includes the status condition, so a real contract would also require `criteria.status` to have a value if doing an equality comparison. To support an optional status, use SQL-building branches like the earlier examples; `= NULL` is not equivalent to `IS NULL` in SQL.

## 7. Passing collections should use explicit names

Mapper:

```java
@SelectProvider(type = AccountSqlProvider.class, method = "findByIds")
List<AccountRow> findByIds(@Param("ids") List<Long> ids);
```

Provider receiving collection by name:

```java
public static String findByIds(@Param("ids") java.util.List<Long> ids) {
    String base = "SELECT id, email FROM app_account";
    if (ids == null || ids.isEmpty()) {
        return base + " WHERE 1 = 0";
    }

    java.util.StringJoiner items =
            new java.util.StringJoiner(", ", "(", ")");
    for (int index = 0; index < ids.size(); index++) {
        items.add("#{ids[" + index + "]}");
    }
    return base + " WHERE id IN " + items + " ORDER BY id";
}
```

A list of two IDs produces two bind paths:

```text
#{ids[0]}
#{ids[1]}
```

The loop concatenates indices generated by the program, not ID values into SQL. Elements are still fetched from the original collection during binding.

A collection without `@Param` may be wrapped by MyBatis under names such as `collection`, `list`, or another name depending on type and version. Do not rely on those implicit rules when an explicit name like `ids` makes the contract easier to understand.

The example defines `null` and an empty collection as returning an empty result. If the API requires treating `null` as an error, check and throw a clear error. Do not generate `IN ()` or omit the condition and accidentally read the entire table.

The input collection should also not be modified concurrently while the provider builds SQL and MyBatis binds parameters. If the element count changes between those two steps, placeholder count and actual elements may no longer match. For data shared across threads, take an appropriate snapshot before calling the mapper.

## 8. An application-passed Map vs. the MyBatis parameter map

Suppose the application creates:

```java
Map<String, Object> values = Map.of("status", "ACTIVE");
```

There are two different contracts:

| Mapper signature | Placeholder to access status |
| --- | --- |
| `find(Map<String, Object> values)` | `#{status}` |
| `find(@Param("values") Map<String, Object> values)` | `#{values.status}` |

In the second row, a provider with only a `Map<String, Object>` parameter may be receiving the wrapper map created by MyBatis, inside which `values` is the application's map. Do not assume it is the original inner map itself.

Clear way to read when the mapper names it `values`:

```java
Map<?, ?> values = (Map<?, ?>) parameters.get("values");
Object status = values.get("status");
```

If the mapper does not name it and directly receives the application map, the provider can read `parameters.get("status")` per that structure.

This shows that the Java type `Map` alone is not enough to describe the contract. You must know whether the map sits at the root or under a parameter name.

## 9. Providers are not required to receive every bound value

A provider may only need to know whether a filter is enabled; other values can appear only in placeholders.

For example, a mapper takes `filter`, `limit`, and `offset`. The provider can read `filter` to decide conditions and then return:

```sql
SELECT id, email
FROM app_account
WHERE status = #{filter.status}
ORDER BY id
LIMIT #{limit} OFFSET #{offset}
```

The provider does not need to convert `limit` or `offset` to strings itself. If it does not use them to choose structure or validate the contract, the provider does not need to read them.

A provider taking no arguments can also return static SQL containing valid placeholders from the mapper. Conversely, a provider receiving many arguments does not automatically make them appear in SQL; only placeholders or generated structure affect the statement.

Do not create a new map containing only the values used by the provider and think MyBatis will bind from that new map. The provider's return value is SQL; it is not an API for replacing the entire parameter object with an arbitrary structure.

## 10. ProviderContext is metadata, not business data

`ProviderContext` can be added to a provider signature when the mapper or database ID is needed:

```java
public static String searchWithContext(
        @Param("filter") AccountFilter filter,
        @Param("limit") int limit,
        ProviderContext context) {
    // Can use context to select SQL structure based on configuration.
    return buildNamedFilterSql(filter, limit);
}
```

Import:

```java
import org.apache.ibatis.builder.annotation.ProviderContext;
```

The mapper must point `method` to `searchWithContext`, without adding a `ProviderContext` argument to the method the application calls. MyBatis supplies this context to the provider.

Do not write `#{context.databaseId}` just because the provider has a variable named `context`. It is not a business parameter inside the Mapper's input object.

Database ID in context is metadata resolved by MyBatis from configuration. If using it to pick a dialect, test every value the application supports. It does not switch DataSources automatically or guarantee the same pagination clause works across all database systems.

## 11. Nullable data, primitive types, and side effects

### Null must have a clear meaning

Distinguish:

- The filter object does not exist.
- The object exists, but a property is `null`.
- A collection exists, but is empty.
- An empty value such as the string `""`.

They do not automatically carry the same meaning. The provider should follow the command or service contract rather than having each branch normalize differently.

If a provider argument is primitive, MyBatis cannot pass `null` into it. Choose a wrapper type when `null` is a valid state; choose a primitive with validation when a value is required.

### Do not mutate parameters while generating SQL

A provider should read data and build SQL using local variables. Do not alter filter state, remove list elements, or attach extra entries to the original map as a hidden communication channel with the binding step.

Mutating data can make results depend on call order, causing bugs when callers reuse objects or when the provider is called multiple times to construct BoundSql. Data requiring normalization should be normalized at a clear boundary before calling the mapper or by creating a new command.

## 12. Parameter path reference table

| Mapper input | Structure to picture | Sample placeholder |
| --- | --- | --- |
| Single JavaBean, no `@Param` | JavaBean at root | `#{status}` |
| Single JavaBean, `@Param("filter")` | Map containing `filter` | `#{filter.status}` |
| Multiple arguments with `@Param` | Map containing declared names | `#{filter.status}`, `#{limit}` |
| Single map without `@Param` | Map entries at root | `#{status}` |
| Single map with `@Param("values")` | Wrapper map containing map `values` | `#{values.status}` |
| List with `@Param("ids")` | Map containing list `ids` | `#{ids[0]}` |

The table describes bind paths. A provider signature can choose to receive the entire structure or receive arguments resolved by name, without changing the bind paths themselves.

## 13. Testing at the right boundary

### Direct provider tests

Example map corresponding to a mapper with `@Param("filter")` and `@Param("limit")`:

```java
@Test
void providerUsesMapperParameterPaths() {
    AccountFilter filter = new AccountFilter("ACTIVE", "an@example.com");
    Map<String, Object> parameters = Map.of(
            "filter", filter,
            "limit", 20);

    String sql = AccountSqlProvider.search(parameters);

    assertTrue(sql.contains("#{filter.status}"));
    assertTrue(sql.contains("#{filter.email}"));
    assertTrue(sql.contains("#{limit}"));
    assertFalse(sql.contains("an@example.com"));
}
```

For a provider receiving individual arguments, a direct Java call only tests the SQL-building logic. It does not check whether MyBatis properly resolves `@Param` to pass those arguments.

### Integration tests with the real Mapper

| Case | What to verify |
| --- | --- |
| JavaBean without `@Param` | Root-property placeholders bind properly |
| Named JavaBean | `filter.property` path works |
| Provider taking map | Reads the exact keys exposed by Mapper |
| Provider taking named arguments | Different order from mapper still receives right values |
| Multi-element list | Indexed placeholders bind completely |
| Empty or null list | Behavior matches chosen contract |
| Application map with wrapper | Properly distinguishes `status` from `values.status` |
| Null in optional property | SQL omits or handles condition per design |
| Provider variable renamed | Placeholders still use Mapper's naming contract |

Use test data with clearly distinct values to detect swapped arguments. If two filters receive the same string, a parameter-swapping bug might go unnoticed.

Mock-mapper tests are not enough to verify MyBatis parameter resolution. At a minimum, the provider signature shapes actually used in the project need a test path running through the mapper proxy and real configuration.

## 14. Diagnosing common errors

| Symptom | Cause to check |
| --- | --- |
| Parameter `filter` not found | Mapper lacks that name or provider receives a different structure than expected |
| Getter for `filter` not found | Using `filter.status` while the JavaBean sits at the root |
| `ClassCastException` reading map | Wrong wrapper cast or confusing wrapper map with application map |
| Cannot pass null to provider | Primitive argument where actual data is nullable |
| Generated SQL looks right but bind fails | Placeholders follow provider variable names instead of Mapper names |
| Same provider works intermittently | Shared input or builder mutated across calls |
| Wrong provider method chosen | Wrong `method`, unsupported signature, or ambiguous overloads |

When an error happens, sketch the expected parameter layout first: what is the root object, what names exist, and what type does each name hold? Comparing that diagram against the Mapper signature, provider signature, and placeholders is usually faster than changing names randomly until the statement runs.

## 15. Key takeaways

Parameter names on the Mapper form the contract for the statement. The provider receives data to generate SQL, while placeholders are resolved by MyBatis from the Mapper's input structure. Those two steps do not rename things for each other.

With multiple parameters, use explicit `@Param` annotations and pick an easy-to-test provider signature: accepting a named map or matching named arguments. Set clear rules for null, empty collections, and required data, keep the provider free of side effects, and test both SQL generation logic and calls through real MyBatis.
