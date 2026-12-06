# Passing a Single Value into a Statement

## 1. Objectives and Scope

In the **Parameters** chapter of the **MYBATIS** module, the starting case is a Mapper method that accepts a single value, such as a `Long` ID, a `String` email, or a `BigDecimal` monetary threshold.

MyBatis lets developers write SQL directly while taking care of extracting the Java value, converting it with a `TypeHandler`, and binding it to the JDBC statement. For input values, the standard notation is `#{...}` to keep SQL and parameter data in two separate roles.

After this lesson, you will be able to:

- Declare a Mapper method that accepts a single value.
- Write parameter placeholders without manually adding quotes.
- Explain what the name inside `#{...}` means when a single parameter is passed directly.
- Distinguish between cases without `@Param` and cases with `@Param`.
- Handle `NULL` inputs and distinguish them from queries that return no rows.
- Avoid confusing `parameterType`, Java variable names, column names, and parameter names.

This lesson focuses on input parameters of prepared statements in standard MyBatis 3 usage. The examples do not require complex dynamic SQL, batching, or custom data types.

## 2. What Is a Single Value?

A single value is typically a value that a suitable `TypeHandler` can convert directly into a single JDBC parameter.

| Java Value | Illustrative Use Case |
| --- | --- |
| `Long` or `Integer` | ID, quantity, or numeric code |
| `String` | Email, status, or keyword |
| `BigDecimal` | Monetary amount or decimal threshold |
| Supported date/time types | Timestamp or date boundary for filtering data |
| Enum with an appropriate handler | Status represented according to a storage contract |

Do not equate "one Java argument" with "one single value." A method that accepts a DTO with multiple properties still has only one argument, but the SQL will read the DTO's properties. Lists or arrays also have their own wrapping and access rules.

In this lesson, the main examples use `Long` and `String` to clarify how a single value is bound without a wrapping request object.

## 3. Flow from Argument to JDBC Placeholder

Consider the Mapper:

```java
UserRow findById(Long id);
```

and the SQL:

```xml
SELECT id, display_name
FROM app_user
WHERE id = #{id}
```

When calling:

```java
mapper.findById(101L);
```

the conceptual flow is:

```text
Java argument: Long with value 101
    -> Mapper/SqlSession receives the parameter object
    -> MyBatis resolves the value and TypeHandler
    -> Prepared SQL: WHERE id = ?
    -> JDBC binds value 101 to the placeholder
    -> Database executes the statement
```

MyBatis does not replace `#{id}` with the string `101` inside the SQL text via application-side string concatenation. It generates a placeholder and assigns the value through the corresponding JDBC mechanism.

The `TypeHandler` is the bridge that converts Java values to JDBC values. For an appropriate `Long` type, for example, the normal execution path can use an operation such as `PreparedStatement.setLong`.

Deciding whether to commit or roll back, retrieving results, and closing the `SqlSession` belong to other responsibilities. Successfully binding a parameter does not mean a write operation has been committed.

## 4. Complete Example with a Direct Single Parameter

Suppose the `app_user` table has columns `id`, `display_name`, `email`, and `status`. The `id` column is the primary key, and `email` is unique by the contract of this example.

### 4.1. Result Object

```java
package example.persistence;

public class UserRow {
    private Long id;
    private String displayName;
    private String email;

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

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

### 4.2. Mapper Interface

```java
package example.persistence;

import java.util.List;

public interface UserMapper {
    UserRow findById(Long id);

    UserRow findByEmail(String email);

    List<UserRow> findByStatus(String status);
}
```

Each method here accepts a single value directly and does not use `@Param`.

### 4.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.UserMapper">
    <resultMap id="userRowMap"
               type="example.persistence.UserRow"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="displayName" column="display_name" />
        <result property="email" column="email" />
    </resultMap>

    <select id="findById"
            parameterType="java.lang.Long"
            resultMap="userRowMap">
        SELECT id, display_name, email
        FROM app_user
        WHERE id = #{id}
    </select>

    <select id="findByEmail"
            parameterType="java.lang.String"
            resultMap="userRowMap">
        SELECT id, display_name, email
        FROM app_user
        WHERE email = #{email}
    </select>

    <select id="findByStatus"
            parameterType="java.lang.String"
            resultMap="userRowMap">
        SELECT id, display_name, email
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>
</mapper>
```

`parameterType` is written explicitly so learners can see the input type. In many ordinary cases, this attribute can be omitted because MyBatis can determine the type from the context and actual value. There is no need to create a `Map` or DTO just to pass a single ID.

### 4.4. Calling the Mapper

```java
try (SqlSession session = factory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);

    UserRow byId = mapper.findById(101L);
    UserRow byEmail = mapper.findByEmail("an@example.com");
    List<UserRow> activeUsers = mapper.findByStatus("ACTIVE");
}
```

The example requires importing `SqlSession`, `List`, and the corresponding classes. The factory must be built, the Mapper/XML must be loaded, and the table must exist.

A method that returns multiple results can still accept only a single input value. The number of parameters and the number of results are two independent concerns.

## 5. What Does the Name Inside #{...} Mean for a Direct Scalar?

This is the most common source of misunderstanding in the single-parameter case.

For a direct scalar without `@Param`, if MyBatis has a suitable `TypeHandler` for the input object type itself, it can bind the entire parameter value without reading a Java property named `id` on the `Long` object.

Therefore, for ordinary SQL like:

```java
UserRow findById(Long id);
```

placeholders such as `#{id}` or another name may still bind the same `Long` value in this direct case. That does not mean `Long` has a Java property named `id`, nor does it mean MyBatis always matches placeholders against Java source variable names.

You should still use a meaningful name:

```xml
WHERE id = #{id}
```

instead of an arbitrary name:

```xml
WHERE id = #{someValue}
```

The reason is that the contract will be easier to read and less surprising when switching to `@Param`, adding another argument, or wrapping the input in a DTO.

### 5.1. Do Not Generalize This Rule to All Input Types

| Input | Typical Name Resolution |
| --- | --- |
| A direct scalar with a suitable handler | Can bind the input object's own value |
| A scalar with `@Param("id")` | Looks up the value by the name `id` in the named parameter object |
| A direct DTO | Reads a property of the DTO |
| A direct Map | Reads the corresponding entry of the Map |
| Multiple arguments | Requires understanding the parameter names generated by MyBatis or defined by `@Param` |

A placeholder that happens to work with a scalar is not proof that it will keep working when the method signature changes.

### 5.2. Actual Java Parameter Names Are Not Required for the Scalar Example

Compiler parameter-name metadata and the `useActualParamName` setting matter in situations where name resolution applies. However, do not explain binding a simple direct `Long` by assuming the compiler had to preserve the variable name `id`.

This difference explains why a method may work when it has only a single scalar, yet start reporting a parameter-name error as soon as a second argument is added.

## 6. Using @Param for Explicit Naming

You can change the signature to:

```java
import org.apache.ibatis.annotations.Param;

UserRow findById(@Param("id") Long id);
```

Corresponding SQL:

```xml
<select id="findById" resultMap="userRowMap">
    SELECT id, display_name, email
    FROM app_user
    WHERE id = #{id}
</select>
```

This is an alternative to the method of the same name in the previous example, not an overload to be declared alongside it.

When `@Param` is present, MyBatis organizes the parameter under the given name. If you change it to:

```java
UserRow findById(@Param("userId") Long id);
```

then the SQL should change to:

```xml
WHERE id = #{userId}
```

Do not continue relying on the "any placeholder name grabs the same scalar" behavior of the direct-argument case.

`@Param` does not change the statement ID. The method still maps to `example.persistence.UserMapper.findById`; the annotation only changes how the input value is accessed.

### 6.1. Is @Param Mandatory for a Single Scalar?

It is not mandatory for simple examples. A reasonable convention is:

- Use a direct scalar for very small operations with one obvious input.
- Use `@Param` if you want an explicit, stable access name in the Mapper.
- Whenever a signature changes, recheck placeholders and dynamic SQL expressions.

If you add `@Param` to a statement that currently specifies the scalar's `parameterType`, review that configuration because the parameter object passed into the Mapper now has a named wrapper layer. You can usually omit `parameterType` so MyBatis resolves it from context, or declare type information on the specific parameter mapping when needed.

Do not add `@Param` just to fix an error whose real cause is an unloaded XML file or a mismatched statement ID.

## 7. Do Not Put Quotes Around #{...}

Correct way with strings:

```xml
WHERE email = #{email}
```

Incorrect way:

```xml
WHERE email = '#{email}'
```

MyBatis converts the placeholder into `?`. If wrapped in quotes, the SQL can become:

```sql
WHERE email = '?'
```

The `?` character is now inside a SQL literal rather than being an actual placeholder. The driver may report a parameter count error, or the statement may behave incorrectly.

Do not manually add quotes to a `String`, and do not manually escape single quotes before passing the string into `#{...}`. Pass the raw value and let parameter binding handle data boundaries.

For example:

```java
mapper.findByEmail("o'hara@example.com");
```

The single quote is part of the bound email value. You do not need to double it into two single quotes before passing it to the Mapper under normal prepared-statement execution.

## 8. #{...} and ${...} Serve Two Different Purposes

| Syntax | Primary Role in SQL Mapper |
| --- | --- |
| `#{value}` | Creates a placeholder and binds the value via JDBC |
| `${value}` | Substitutes the content directly into the SQL text |

For IDs, emails, statuses, and ordinary filter values, use `#{...}`.

Example to avoid for arbitrary input data:

```xml
WHERE email = '${email}'
```

This splices content into the SQL text, which can alter statement structure and cause errors or SQL injection. It also does not go through the same value-binding and `TypeHandler` path as `#{...}`.

Conversely, a JDBC placeholder cannot replace every structural part of SQL. For example:

```xml
ORDER BY #{columnName}
```

does not mean the string value will become a column name to sort by as intended. If you need to choose a column name or sort direction, you must design a controlled allowlist or appropriate dynamic SQL. That is a statement-structure problem, distinct from binding a value.

## 9. parameterType, Java Type, and JDBC Type

### 9.1. parameterType Does Not Name a Parameter

```xml
parameterType="java.lang.Long"
```

describes the statement's input type in the appropriate configuration context. It does not create a parameter named `Long`, does not rename `id`, and does not decide which column is filtered.

The SQL statement decides that:

```xml
WHERE id = #{id}
```

### 9.2. Java Types Should Match Data Semantics

If the application's key is a `Long`, pass a `Long` rather than passing a numeric string and expecting the database to cast it:

```java
mapper.findById(101L);
```

This keeps the Java contract clear and reduces conversion differences across database engines.

For money, `BigDecimal` is usually more suitable than arbitrary string conversions or floating-point types when business logic requires decimal precision. However, scale, rounding, and currency rules must still be designed separately.

### 9.3. Specifying jdbcType When Needed

You can write:

```xml
WHERE id = #{id, jdbcType=BIGINT}
```

or:

```xml
WHERE email = #{email, jdbcType=VARCHAR}
```

JDBC type metadata helps determine how to bind when needed, especially when the value may be `null` and the driver requires an explicit SQL type.

`jdbcType=BIGINT` is not a SQL `CAST` command, nor does it turn an invalid input into a valid ID. The `TypeHandler` performs conversion according to the type contract, while input validation belongs to application logic.

## 10. NULL: Binding Successfully Does Not Guarantee Correct Condition Semantics

### 10.1. Distinguish Three Situations

```text
Null input parameter
    -> The application has no value to search with.

Database column is SQL NULL
    -> The record has an empty/null value in that column.

SELECT finds no rows
    -> No record matches the condition.
```

These three situations are not synonymous and should not be conflated just because Java can represent several cases with `null`.

### 10.2. Equality Comparison with NULL

If the input `email` is `null`, the clause:

```xml
WHERE email = #{email, jdbcType=VARCHAR}
```

may bind SQL `NULL` technically, but comparing with `NULL` using `=` does not mean "find rows where `email IS NULL`."

To find null columns, you need SQL with `IS NULL` semantics. To treat `null` as "do not filter by email," you need a different optional-condition design. MyBatis does not infer either meaning from a `null` value on its own.

### 10.3. Rejecting Null for Required Parameters

For an API that looks up by a required ID:

```java
public UserRow findRequiredById(Long id) {
    if (id == null || id <= 0L) {
        throw new IllegalArgumentException("ID must be positive");
    }

    try (SqlSession session = factory.openSession()) {
        UserMapper mapper = session.getMapper(UserMapper.class);
        return mapper.findById(id);
    }
}
```

This example sits in a class that already has a `factory` field and the necessary imports. The method name here indicates a required input ID; handling the case where no user is found still needs its own contract if the application wants to throw an error instead of returning `null`.

Using the primitive `long` type prevents passing Java `null` in a normal signature, but it does not by itself prove the ID is positive or that the record exists.

## 11. Reusing One Scalar Multiple Times in SQL

You can use the same input value in multiple places:

```xml
<select id="findInvolvedTransfers" resultType="map">
    SELECT id, sender_id, receiver_id
    FROM money_transfer
    WHERE sender_id = #{accountId}
       OR receiver_id = #{accountId}
    ORDER BY id
</select>
```

Illustrative method:

```java
List<Map<String, Object>> findInvolvedTransfers(
    @Param("accountId") Long accountId
);
```

To execute this, the `money_transfer` table, imports, and statement registration must be in place. The example only highlights reusing a single value.

The prepared SQL has two placeholders, and both are bound to the same `accountId`:

```sql
WHERE sender_id = ? OR receiver_id = ?
```

The number of JDBC placeholders does not have to equal the number of Java method arguments. One value can appear multiple times; MyBatis still sets each required position.

## 12. With Dynamic SQL or Direct SqlSession Calls

### 12.1. Referencing the Root Object in Dynamic SQL

For a direct scalar without `@Param`, `_parameter` is how you reference the root parameter object in MyBatis dynamic SQL context.

Conceptual example of checking the root scalar:

```xml
<if test="_parameter != null">
    AND status = #{status}
</if>
```

This snippet only illustrates how to check; it must be placed inside a properly structured SQL statement. If `null` makes the filter disappear, the query may return more data than expected. Only use that behavior when the business contract genuinely wants an optional condition.

With `@Param("status")`, write the expression using the assigned name:

```xml
<if test="status != null">
    AND status = #{status}
</if>
```

Do not use `_parameter != null` as a check for the `status` value in all cases, because the root object may now be a structure holding named parameters and will still be non-null even when `status` inside it is `null`.

### 12.2. Passing a Scalar via SqlSession

You do not have to invoke statements only through a Mapper interface:

```java
UserRow user = session.selectOne(
    "example.persistence.UserMapper.findById",
    101L
);
```

This call passes the `Long` directly to the statement. A `@Param` annotation on a Mapper method does not automatically apply to a string-based `SqlSession` call, because that call does not go through the Mapper method's argument-processing step.

If the SQL is designed for a named parameter structure or property path, the direct caller must supply the corresponding object. Do not assume every way of calling the same statement shares the same parameter wrapper.

## 13. Common Errors and How to Distinguish Them

| Symptom | What to Check |
| --- | --- |
| Statement not found error | Namespace, ID, and Mapper resources; not a scalar binding error yet |
| Parameter name not found after adding `@Param` | Does the placeholder match the assigned name? |
| Parameter name error after adding a second argument | Parameter rules changed; explicit naming is needed |
| Driver reports invalid parameter index/count | Were quotes placed around `#{...}` or was SQL malformed? |
| Numeric-looking ID causes unexpected SQL casting | Are the Java type and column type consistent? |
| Passing `null` fails to find rows with `NULL` columns | Distinguish `=` from `IS NULL` |
| String with quotes breaks SQL | Was `${...}` or manual string concatenation used? |
| Name is right, but type conversion fails | `TypeHandler`, JDBC type, and actual data |
| One input returns multiple rows, but method returns a single object | SQL conditions and uniqueness of results |

Investigate in order: was the statement resolved, what is the actual parameter object, by what name is the value retrieved, which handler converts it, and does the SQL have the right semantics?

Do not change `resultMap` to fix a parameter-not-found error. `resultMap` controls the output direction; input errors must be fixed in the parameter contract or parameter mapping.

## 14. Cases to Verify When Applying

An integration test for a scalar should use predetermined data and verify:

1. An existing ID returns the right user.
2. A non-existent ID returns the expected single-row contract result.
3. A `String` with special characters is still bound as data.
4. Status filtering returns the exact expected result set, not just the right row count.
5. `null` is rejected or handled according to the designed policy.
6. When `@Param` is added, placeholders and dynamic expressions use the right name.
7. The Java type of the value fits the target schema and driver.

Do not inspect only a log string that looks like SQL with values interpolated. Logs may just be a human-readable representation; the execution mechanism must be understood in terms of SQL with placeholders and JDBC bind operations.

Mocking a Mapper is useful for testing service logic, but it does not prove that placeholders, `TypeHandler`s, or the driver work properly. The examples in this lesson are instructional material, not confirmation that tests have been run in the current environment.

## 15. Self-Check

1. Must a method that accepts a `Long` directly create a DTO containing only the ID?
2. Why can `#{id}` be used with `Long` even though `Long` has no `id` property?
3. After adding `@Param("userId")`, which name should the SQL reference?
4. Why should you not write `WHERE email = '#{email}'`?
5. Does binding Java `null` automatically turn `=` into `IS NULL`?
6. Does `parameterType="java.lang.Long"` name the parameter `Long`?
7. Can one argument be bound to two placeholders?
8. Why is `_parameter != null` not guaranteed to check the value inside `@Param`?

**Suggested Answers:**

1. No. A scalar with a suitable handler can be passed directly.
2. In the direct scalar case, MyBatis can use the input object's own value instead of reading a property matching the placeholder name.
3. Use `#{userId}` and the matching name in dynamic expressions.
4. A JDBC placeholder must not be placed inside a string literal; MyBatis and the driver handle binding the `String` value.
5. No. SQL semantics must be designed explicitly.
6. No. It describes the type; it does not create a parameter name or a filter condition.
7. Yes. The same value can be assigned to each required JDBC position.
8. The root object may be a parameter-holder structure; that structure is non-null even while the named value inside it is `null`.

With a single value, keep three decisions clear: **which Java value is passed, whether MyBatis reads it directly or by what name, and what semantics the SQL uses it with**. When these three align, a Mapper can keep a concise signature while binding parameters clearly and safely.