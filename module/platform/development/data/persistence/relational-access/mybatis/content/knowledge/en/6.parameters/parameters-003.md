# Passing a Map and Determining Which Key Names Are Used

## 1. A Map Is an Input Contract for the Mapper

In the **MYBATIS** module, Java applications write SQL directly and use MyBatis to bind parameters and map results back to objects consistently. When passing a `Map` into a Mapper, every key is part of the contract between Java code and parameter expressions in SQL.

This lesson belongs to the **Parameters** chapter and focuses on the question: where do expressions such as `#{tenantId}`, `#{filters.status}`, or `#{filters.customer.id}` actually look up their values?

A `Map` is convenient when you have a flexible set of filters or inputs built conditionally. However, it does not offer the same compile-time checking for field names and data types as a dedicated parameter class. Misspelling a key can cause errors, produce `null` values, or prevent a dynamic SQL condition from being generated.

After this lesson, you should be able to:

- Distinguish between a `Map` passed directly and a `Map` named with `@Param`.
- Write parameter expressions that match the exact input structure.
- Distinguish between a missing key, a `null` value, and an empty string.
- Validate value types, required parameters, and data ranges before calling the Mapper.
- Stay safe when using a `Map` with dynamic SQL, lists, and partial updates.

These principles still apply when using `TypeHandler`s, transactions, caching, batching, or Spring Boot integration; none of those components automatically fix an incorrect `Map` key contract.

## 2. The Most Important Naming Rule

Consider a `Map`:

```java
Map<String, Object> filters = new HashMap<>();
filters.put("tenantId", 10L);
filters.put("status", "PAID");
```

The Java variable name is `filters`, but a variable name does not automatically become a prefix in every case. You must read the Mapper signature to know the parameter context:

| Mapper Signature | Typical Expressions |
| --- | --- |
| `findIds(Map<String, Object> filters)` | `#{tenantId}`, `#{status}` |
| `findIds(@Param("filters") Map<String, Object> filters)` | `#{filters.tenantId}`, `#{filters.status}` |
| `findIds(@Param("tenantId") long tenantId, @Param("filters") Map<String, Object> filters)` | `#{tenantId}` and `#{filters.status}` |

The table covers Mappers invoked in the standard way with the `Map` input above. Do not rely on auto-generated names such as `param1` as your primary contract when you can declare explicit names with `@Param`.

An effective question to ask when hitting a binding error is:

> At the root of the parameter context, do we have the input `Map` itself, or a structure holding that `Map` under a declared name?

## 3. A Single Map Without @Param

### 3.1. Mapper Interface

```java
public interface RawOrderMapper {
    List<Long> findIds(Map<String, Object> parameters);
}
```

`List` and `Map` belong to `java.util`. Assume the XML namespace matches the fully qualified interface name and the Mapper is registered.

### 3.2. Input Values

```java
Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 10L);
parameters.put("status", "PAID");
List<Long> ids = mapper.findIds(parameters);
```

### 3.3. Corresponding SQL

```xml
<select id="findIds" resultType="long">
    SELECT id
    FROM orders
    WHERE tenant_id = #{tenantId}
      AND status = #{status}
    ORDER BY id
</select>
```

The `Map` is used directly as the parameter object. The expression `#{status}` looks up the value under the key `status`.

Do not write `#{parameters.status}` just because the interface parameter is named `parameters`. In this single-Map case without `@Param`, the Java variable name does not wrap the entries in an extra `parameters` layer.

Compiler settings that retain parameter names or `useActualParamName` are no reason to ignore the rules of the concrete input structure. When you want an explicit prefix, declare `@Param` and use that exact prefix.

## 4. A Map Named with @Param

### 4.1. Mapper Interface

```java
package example.mybatis;

import java.util.List;
import java.util.Map;
import org.apache.ibatis.annotations.Param;

public interface OrderSearchMapper {
    List<Long> searchIds(@Param("filters") Map<String, Object> filters);
}
```

### 4.2. Structure to Visualize

```text
Mapper parameter context
  └─ filters
      ├─ tenantId → 10L
      └─ status   → "PAID"
```

The name `filters` comes from `@Param("filters")`, not a key you are forced to insert inside the input `Map`.

### 4.3. SQL Must Use the Prefixed Path

```xml
<select id="searchIds" resultType="long">
    SELECT id
    FROM orders
    WHERE tenant_id = #{filters.tenantId}
      AND status = #{filters.status}
    ORDER BY id
</select>
```

The caller still passes the `Map` containing `tenantId` and `status` entries directly:

```java
Map<String, Object> filters = new HashMap<>();
filters.put("tenantId", 10L);
filters.put("status", "PAID");
List<Long> ids = mapper.searchIds(filters);
```

Do not add an extra `filters` entry containing the `Map` itself just to mimic the prefix. If you add an extra wrapping layer manually, the data structure changes and the SQL path would have to change with it.

If you change the annotation to `@Param("criteria")`, you must change the expressions to `#{criteria.tenantId}`, `#{criteria.status}`, and update the corresponding dynamic SQL expressions. Do not update only `#{...}` while forgetting the `test` attributes of `<if>` tags.

## 5. Multiple Parameters and a Map

Example moving the required tenant outside the `Map`:

```java
List<Long> searchIds(
        @Param("tenantId") long tenantId,
        @Param("filters") Map<String, Object> filters);
```

SQL:

```xml
<select id="searchIds" resultType="long">
    SELECT id
    FROM orders
    WHERE tenant_id = #{tenantId}
    <if test="filters != null and filters.status != null">
        AND status = #{filters.status}
    </if>
    ORDER BY id
</select>
```

The entries of `filters` are not merged into the root context. If the `Map` also contains an entry named `tenantId`, then:

```text
#{tenantId}          → the outer tenantId parameter
#{filters.tenantId}  → the tenantId entry inside the Map
```

These are two different paths. Avoid keeping two copies of the same required piece of data without a clear purpose, as they can contradict each other.

Separating `tenantId` from the filter `Map` also makes it clear that `tenantId` is a required input. Still, that value must come from an authorized context and access rules, rather than blindly trusting whatever a client sends.

## 6. Key Names Must Match Exactly and Are Not Normalized Automatically

With a standard `HashMap<String, Object>`, the following keys are all distinct:

```text
status
Status
STATUS
orderStatus
order_status
```

If Java code does:

```java
filters.put("order_status", "PAID");
```

then expressions for that structure must reference the exact key, such as `#{filters.order_status}`. Writing `#{filters.orderStatus}` does not automatically convert a `snake_case` key to `camelCase`.

Settings such as `mapUnderscoreToCamelCase` relate to MyBatis result mapping mechanisms, not an automatic key renamer for every entry in an input `Map`.

Practical naming conventions:

- Use simple, consistent `String` key names such as `tenantId`, `minTotal`, and `customer`.
- Avoid spaces, dots, or brackets in key names unless there is a special requirement.
- Reserve dots for nested structural paths.
- For contracts reused in multiple places, consider key-name constants or a dedicated parameter class.

Do not rely on `put` insertion order for key naming. MyBatis does not resolve `#{status}` by picking the second or third entry in the `Map`.

## 7. Nested Maps and Property Paths

Creating the input:

```java
Map<String, Object> customer = new HashMap<>();
customer.put("id", 901L);

Map<String, Object> filters = new HashMap<>();
filters.put("tenantId", 10L);
filters.put("customer", customer);
```

With a signature having `@Param("filters")`, the path:

```xml
#{filters.customer.id}
```

is interpreted structurally as:

```text
filters → customer entry → id entry → 901L
```

It is not equivalent to creating a flat entry:

```java
filters.put("customer.id", 901L);
```

Dotted expressions normally represent navigation through nested structures; do not use flat keys containing dots and expect every access mechanism to treat them as literal keys.

If `customer` may be absent, dynamic conditions must reflect that:

```xml
<if test="filters.customer != null and filters.customer.id != null">
    AND customer_id = #{filters.customer.id}
</if>
```

Do not assume every nested path with a `null` intermediate element is handled identically across all expressions. Checking structure and null contracts at the input boundary reduces surprises.

## 8. Missing Key, Null, and Empty String Are Three Different States

```java
Map<String, Object> values = new HashMap<>();
// No phone entry.

values.put("phone", null);
// Has phone entry with null value.

values.put("phone", "");
// Has phone entry with empty string value.
```

With a Java `Map`:

```java
values.get("phone");
values.containsKey("phone");
```

`get` returns `null` for both a missing key and a key present with a `null` value. `containsKey` distinguishes those two states.

### 8.1. Not Every Missing Key Causes "Parameter Not Found"

Distinguish two layers:

- An ordinary input `HashMap` may simply return `null` when an absent key is accessed. When bound, the value may become `NULL` or raise a type error depending on configuration and driver.
- The parameter structure MyBatis builds to manage `@Param` names may throw an error when a top-level name does not exist.

For example, with `@Param("filters")`:

```text
#{status}          → wrong layer if only the name filters exists at root
#{filters.status}  → right layer; the status entry inside can still be missing
```

A wrong prefix may produce a clear error, while a wrong key inside the `Map` may silently evaluate to `null` or cause an `<if>` branch to be skipped. Never conclude all keys are right just because no exception was thrown.

### 8.2. NULL in SQL Is Not an Ordinary Comparison

```xml
AND status = #{filters.status,jdbcType=VARCHAR}
```

If the value is `null`, binding with the proper JDBC type does not turn the condition into `status IS NULL`. SQL has distinct semantics for `NULL`.

If business logic needs rows where the column is `NULL`, write an intentional `IS NULL` branch. If `null` means "omit the filter," use dynamic SQL to omit the entire clause.

### 8.3. Empty Strings Need Their Own Contract

Specify explicitly whether an empty string should be rejected, normalized to "no filter," or treated as a literal value to search for. Do not let each Mapper handle it differently just because a `Map` accepts arbitrary values.

## 9. Complete Example: Filter Map for Finding Order IDs

This example uses PostgreSQL and an `orders` table with columns:

```text
id            BIGINT
 tenant_id    BIGINT
 customer_id  BIGINT
 status       VARCHAR
 total_amount NUMERIC
```

The column names represent the schema needed in a practice project; connection configuration, test data, and Mapper registration must be prepared beforehand. The following focuses on the `Map` contract rather than building an entire application.

### 9.1. Key Contract

| Key Under `filters` | Expected Java Type | Required | Meaning |
| --- | --- | --- | --- |
| `tenantId` | `Long` | Yes | Restricts tenant scope |
| `limit` | `Integer` | Yes | Maximum rows in a single read |
| `status` | `String` | No | A supported order status |
| `minTotal` | `BigDecimal` | No | Minimum total amount, non-negative |
| `customer` | `Map<String, Object>` | No | Customer information group |
| `customer.id` | `Long` inside `customer` Map | When `customer` is present | Positive customer ID |

The row `customer.id` describes a path, not a flat key containing a dot.

### 9.2. Creating the Map via a Validating Factory

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;

public final class OrderFilterFactory {
    private OrderFilterFactory() {
    }

    public static Map<String, Object> create(
            long tenantId,
            int limit,
            String status,
            BigDecimal minTotal,
            Long customerId) {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("tenantId must be positive");
        }
        if (limit < 1 || limit > 200) {
            throw new IllegalArgumentException("limit must be between 1 and 200");
        }
        if (minTotal != null && minTotal.signum() < 0) {
            throw new IllegalArgumentException("minTotal cannot be negative");
        }
        if (customerId != null && customerId <= 0) {
            throw new IllegalArgumentException("customerId must be positive");
        }

        Map<String, Object> filters = new HashMap<>();
        filters.put("tenantId", tenantId);
        filters.put("limit", limit);
        if (status != null) {
            String normalizedStatus = status.trim();
            if (!"NEW".equals(normalizedStatus)
                    && !"PAID".equals(normalizedStatus)
                    && !"CANCELLED".equals(normalizedStatus)) {
                throw new IllegalArgumentException("Invalid status");
            }
            filters.put("status", normalizedStatus);
        }
        if (minTotal != null) {
            filters.put("minTotal", minTotal);
        }
        if (customerId != null) {
            Map<String, Object> customer = new HashMap<>();
            customer.put("id", customerId);
            filters.put("customer", customer);
        }
        return filters;
    }
}
```

The limit of `200` is a convention of this exercise, not a MyBatis default. Status rules also belong to the application, not an automatic inference from key names.

This method builds a read-filter `Map` for the query. If other callers are allowed to pass arbitrary `Map`s into the same Mapper, equivalent validation rules must be maintained; the type `Map<String, Object>` alone does not prevent them from omitting `tenantId` or changing value types.

### 9.3. Mapper XML

Use the `OrderSearchMapper` interface with `@Param("filters")` declared earlier:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.OrderSearchMapper">
    <select id="searchIds" resultType="long">
        SELECT id
        FROM orders
        WHERE tenant_id = #{filters.tenantId,jdbcType=BIGINT}
        <if test="filters.status != null">
            AND status = #{filters.status,jdbcType=VARCHAR}
        </if>
        <if test="filters.minTotal != null">
            AND total_amount &gt;= #{filters.minTotal,jdbcType=NUMERIC}
        </if>
        <if test="filters.customer != null and filters.customer.id != null">
            AND customer_id = #{filters.customer.id,jdbcType=BIGINT}
        </if>
        ORDER BY id
        LIMIT #{filters.limit,jdbcType=INTEGER}
    </select>
</mapper>
```

The tenant condition is always present in SQL rather than wrapped in an `<if>` that silently drops the filter when input is missing. At the same time, invalid `Map`s must still be rejected before the call instead of treating `null` binding as a business validation mechanism.

### 9.4. Calling Within a Session Scope

```java
Map<String, Object> filters = OrderFilterFactory.create(
        10L, 50, "PAID", new BigDecimal("100000"), 901L);

try (SqlSession session = factory.openSession()) {
    OrderSearchMapper mapper = session.getMapper(OrderSearchMapper.class);
    List<Long> ids = mapper.searchIds(filters);
    System.out.println(ids);
}
```

`Map` and `List` belong to `java.util`; `BigDecimal` belongs to `java.math`; `SqlSession` belongs to `org.apache.ibatis.session`. Assume `factory` is already built and the Mapper XML is registered under the exact namespace.

### 9.5. Binding Order Comes from SQL

The SQL after processing dynamic parts is conceptually:

```sql
SELECT id
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND total_amount >= ?
  AND customer_id = ?
ORDER BY id
LIMIT ?
```

| JDBC Position | Path | Example Value |
| --- | --- | --- |
| 1 | `filters.tenantId` | `10L` |
| 2 | `filters.status` | `PAID` |
| 3 | `filters.minTotal` | `BigDecimal("100000")` |
| 4 | `filters.customer.id` | `901L` |
| 5 | `filters.limit` | `50` |

Even though Java inserted `limit` into the `Map` early on, it is still bound at the final position according to the SQL. `HashMap` does not need to preserve entry order for this example to work properly. Switching to `LinkedHashMap` can make logs easier to read, but it does not change parameter ordering rules.

## 10. Value Types in a Map and TypeHandler

`Map<String, Object>` permits mixed Java types, which removes compile-time type enforcement per key.

For example, create:

```java
filters.put("tenantId", 10L);
filters.put("minTotal", new BigDecimal("100000"));
filters.put("limit", 50);
```

Do not assume strings like these will always be converted properly by the driver:

```java
filters.put("tenantId", "10");
filters.put("minTotal", "100000");
```

MyBatis selects conversion logic based on type metadata and an appropriate `TypeHandler`. Java strings and numbers do not automatically share the same JDBC contract across all databases.

Points to keep clear:

- Parse and validate data at the input boundary before building the `Map` used for querying.
- For money, use an appropriate representation such as `BigDecimal`.
- For enums or custom domain types, use a `TypeHandler` designed for the storage contract.
- `jdbcType` describes the associated JDBC type, especially helpful for certain `null` cases; it is not a validator for all input data.
- `parameterType="map"`, if declared in XML, does not enumerate or enforce `Map` keys and does not automatically turn strings into arbitrary target types.

When configuring explicit type conversions, ensure `javaType`, `jdbcType`, `TypeHandler`, and the actual runtime value are compatible. Do not add attributes at random just to mask a wrong-type input bug.

## 11. Lists Inside a Map and foreach

A `Map` can hold a list:

```java
filters.put("ids", java.util.Arrays.asList(1001L, 1002L));
```

With a `Map` named `filters`, SQL can use `collection="filters.ids"`:

```xml
<choose>
    <when test="filters.ids != null and filters.ids.size() > 0">
        AND id IN
        <foreach collection="filters.ids"
                 item="orderId"
                 open="(" separator="," close=")">
            #{orderId}
        </foreach>
    </when>
    <otherwise>
        AND 1 = 0
    </otherwise>
</choose>
```

This conditional snippet expresses the contract **match only within the provided ID set**. A `null` or empty list returns no rows rather than dropping the condition and scanning a wider scope.

If business rules define "no list sent means no ID filter," design a different contract and test missing/`null`/empty states explicitly. Do not casually mix those two meanings.

`orderId` is the element variable created by `<foreach>` in the dynamic SQL context, not an entry the caller adds to the `Map`. Do not pass the string `"1001,1002"` and expect `#{filters.ids}` to expand into multiple `IN` parameters.

You also need to limit the number of elements and validate each ID's type according to your database, driver, and feature requirements.

## 12. Partial Updates: When Do You Need containsKey?

In a profile-update command, you might specify:

| `phone` Key State | Business Meaning |
| --- | --- |
| Key absent | Do not modify the phone number |
| Key present, value `null` | Clear the phone number (`NULL`) |
| Key present, string value | Set the new validated value |

Checking only `changes.phone != null` ignores a request to clear the value with `null`. With a `Map` named `changes`, presence can be expressed as:

```xml
<if test="changes.containsKey('phone')">
    phone = #{changes.phone,jdbcType=VARCHAR},
</if>
```

Place that inside `<set>` of the appropriate update statement. You must also verify:

- At least one permitted field is updated, avoiding an empty `SET`.
- `id` and required data-scope conditions are present and valid.
- Key names outside an allowlist are rejected or handled according to contract.
- The new string satisfies data rules, not merely being of type `String`.

Do not use a client-supplied input `Map` as a dynamic list of SQL columns to update every entry automatically. Permitted field names must be controlled by the application.

## 13. SQL Safety When a Map Holds Dynamic Data

Use binding for values:

```xml
WHERE status = #{filters.status}
```

Do not interpolate user-supplied values as syntax:

```xml
WHERE status = '${filters.status}'
```

And do not wrap a binding placeholder in quotes as a string literal:

```xml
WHERE status = '#{filters.status}'
```

When you need to choose a sort column or direction, not every syntactic position can be bound with `#{...}` as a column name. Select from fixed SQL branches instead, for example:

```xml
<choose>
    <when test="filters.sort == 'CREATED_AT_DESC'">
        ORDER BY created_at DESC, id DESC
    </when>
    <otherwise>
        ORDER BY id ASC
    </otherwise>
</choose>
```

At the input layer, check that `sort` belongs to the supported set and define an explicit default. Do not pass arbitrary client strings directly into `${filters.sort}` as raw SQL text.

## 14. Input Map vs. Result Map

These are two independent concepts:

```text
Map parameter
    → how values are supplied to SQL

resultType="map" or Map-structured results
    → how retrieved data is represented
```

Changing `resultType` does not fix input parameter keys. Likewise, `@MapKey` controls organizing a result `Map` by a chosen key, not naming a parameter `Map`.

A method that accepts a `Map` and returns a `List` of objects is completely normal; a method that accepts a DTO and returns a `Map` is also a distinct design. Do not infer identical structure on both sides just because both use the word "Map."

## 15. Lifecycle, Mutation, and Spring Integration

Do not share a `Map` that is being mutated concurrently across requests or tasks. MyBatis needs to read input values from a consistent structure during execution.

For read filters, create a fresh `Map` per operation or use an appropriate copy. If you want to use an unmodifiable `Map`, check your exact usage: some operations, such as populating generated keys or handling output parameters, may need to write back into the parameter object.

Do not assume that mutating a `Map` after passing it to a batch creates an independent snapshot for each call in every respect. Understand binding timing, retained data, and result assignment such as generated keys; build independent input objects when needed.

When a Mapper is injected by Spring, session management follows the integration mechanism, but `@Param` rules and key names must still match the SQL. Spring transactions do not turn `filters.order_status` into `filters.orderStatus` or add a missing `tenantId` key.

## 16. Diagnostics and Testing

| Symptom | First Check |
| --- | --- |
| Parameter `status` not found | Is `@Param("filters")` present while SQL uses `#{status}`? |
| Filter has no effect | Does the `Map` key match the `<if>` test expression? |
| Condition with `null` returns no rows | Is bound `= NULL` being used instead of an intentional `IS NULL` branch? |
| Type error during binding | Is the actual value in the `Map` a `String`, `Long`, or `BigDecimal`? |
| `customer.id` path does not work | Is `customer` a nested `Map`/object, or a flat key with a dot? |
| Query returns too broad a scope | Was a required condition placed inside an optional branch? |
| Empty list produces invalid SQL | Are the empty contract and `foreach` branch handled? |
| Clear-value request ignored | Is `containsKey` used to distinguish absence from `null`? |

Minimum test matrix for the order-search example:

- Valid `tenantId` and `limit` only.
- Each individual filter and combinations of filters.
- Properly structured nested `customer` Map.
- Misspelled key, missing required key, or wrong-type value caught at the validation boundary.
- Empty status string or value outside the allowed set handled per contract.
- Another tenant cannot read data outside the specified query scope.
- No matching rows returns an empty list according to the standard list-query contract.
- For ID-list or partial-update features, test missing/`null`/empty and key-present-with-`null` separately.

Mocking the Mapper does not prove the key names in XML are correct. You need an integration test through MyBatis with test data to verify actual binding and results.

When inspecting logs, mask sensitive data and log enough information to verify key names, types, and execution conditions. You do not need to dump an entire `Map` containing user data to diagnose a parameter-name bug.

## 17. When Should You Replace a Map with a Parameter Class?

A `Map` fits when the data set truly needs flexibility and is tightly controlled. Once the contract stabilizes or is reused by many callers, a dedicated class such as `OrderSearchCriteria` typically helps:

- Expose fields and data types in Java.
- Centralize initialization or validation rules in one place.
- Support IDE refactoring of property names.
- Reduce scattered string key literals.

A parameter class still needs to match SQL expressions and still requires integration testing. It makes the contract clearer; it does not guarantee the SQL itself is business-correct.

If you continue using a `Map`, maintain a key table, a single factory/validation entry point, and clear rules for each `null` state. Do not let a `Map` turn into a place where every caller invents a new key name for the same concept.

## 18. Practice Exercises and Self-Check Questions

In a practice project:

1. Write a method accepting a `Map` directly and verify SQL accesses keys at the root.
2. Switch to `@Param("filters")`, updating both placeholders and `test` expressions with the prefix.
3. Try a misspelled key and compare an alias-level error with a missing key inside the `Map`.
4. Add a nested `customer` Map and use `filters.customer.id`.
5. Add an ID list with an explicit `null`/empty contract.
6. For a sample update, distinguish an absent `phone` key from `phone` set to `null`.

Before finishing, make sure you can answer:

- Why does a Java variable name not always become a SQL prefix?
- How does `#{tenantId}` differ structurally from `#{filters.tenantId}`?
- Why might a `Map` missing a key not throw an exception immediately?
- Does binding order depend on the SQL or on `Map` entry order?
- Does `jdbcType` turn an equality comparison with `null` into `IS NULL`?
- Does `parameterType="map"` enforce the presence of keys?
- When is `containsKey` more important than checking a value for `!= null`?
- Which input rules should move into a parameter class as the contract grows?

A clear `Map` contract starts with the right parameter naming layer, exact key names, and accurate value types. Combining those with validation, intentional dynamic SQL, and data-driven tests lets MyBatis bind parameters consistently while retaining the flexibility of a `Map`.