# Handling SQL `NULL` with Primitive and Wrapper Properties

SQL `NULL` represents the absence of a value in a column. In Java, primitive types like `int`, `long`, and `boolean` cannot hold `null`, whereas wrapper types like `Integer`, `Long`, and `Boolean` can. When MyBatis maps results, property type selection determines whether the application preserves the distinction between **no data** and **data equal to `0` or `false`**.

This lesson belongs to the **Result Mapping** chapter of the **MYBATIS** module. We will examine the path from JDBC to POJOs, the role of `TypeHandler`, `callSettersOnNulls`, scalar results, all-`NULL` rows, and columns that can become `NULL` after a `LEFT JOIN`. The goal is to write SQL intentionally while preserving data semantics when mapping to Java objects.

## 1. `NULL`, `0`, and `false` Are Distinct States

Suppose a table has an age column:

```text
age = NULL  no age information yet
age = 0     information present and value is 0
age = 25    information present and value is 25
```

For a notification opt-in status:

```text
enabled = NULL   choice not yet determined
enabled = false  explicitly set to disabled
enabled = true   explicitly set to enabled
```

If both `NULL` and `0` map into an `int` property, the application can no longer see the difference. With `boolean`, `NULL` and `false` cannot be represented as two distinct values either.

| Java type | Can hold `null`? | Default field value on standard object creation |
| --- | --- | --- |
| `int` | No | `0` |
| `long` | No | `0L` |
| `boolean` | No | `false` |
| `Integer` | Yes | `null` |
| `Long` | Yes | `null` |
| `Boolean` | Yes | `null` |

The table above assumes fields are not assigned another initial value. A constructor or field initializer can pre-set `age = -1`, which also affects the outcome when a setter is not called.

Practical rule: if the result contract allows an absent value, use a Java type capable of representing that state, or convert it to an intentional substitute right inside the query contract.

## 2. JDBC Can Read Primitives Yet Still Needs `NULL` Awareness

JDBC provides methods such as:

```java
int age = resultSet.getInt("age");
boolean ageWasNull = resultSet.wasNull();
```

When the column is SQL `NULL`, `getInt` returns the primitive `0`, while `wasNull()` reports whether the read just performed actually read a `NULL` value.

For boolean:

```java
boolean enabled = resultSet.getBoolean("enabled");
boolean enabledWasNull = resultSet.wasNull();
```

Taking `0` or `false` without checking `wasNull` in manual JDBC code can lose information.

`wasNull()` must be checked for the column read just performed. Calling it after reading another column may inspect the status of that other column instead.

MyBatis uses `TypeHandler`s to read JDBC data. Built-in numeric and boolean handlers handle SQL `NULL` detection rather than treating the primitive value returned from JDBC as the entire answer.

Conceptual flow:

```text
SQL NULL
   |
   v
TypeHandler detects NULL value from JDBC
   |
   v
Java value at mapping layer is null
   |
   +--> Integer/Boolean property can hold null
   |
   +--> int/boolean property cannot hold null
```

Therefore, you should not generalize that "MyBatis always converts `NULL` to `0`." For a POJO with primitive fields, the `0` you observe is usually the field's existing default value when MyBatis cannot assign a `null` value to a primitive property.

## 3. Baseline Example with Nullable Columns

### 3.1. Schema and data

```sql
CREATE TABLE member (
    id BIGINT PRIMARY KEY,
    age INTEGER NULL,
    enabled BOOLEAN NULL,
    credit_limit DECIMAL(12, 2) NULL
);

INSERT INTO member (id, age, enabled, credit_limit)
VALUES (101, NULL, NULL, NULL);

INSERT INTO member (id, age, enabled, credit_limit)
VALUES (102, 0, FALSE, 0.00);

INSERT INTO member (id, age, enabled, credit_limit)
VALUES (103, 25, TRUE, 1500000.00);
```

The schema uses illustrative syntax compatible with database engines supporting `BOOLEAN` and corresponding types. On other engines, adjust column types and sample data to match that engine's boolean support.

### 3.2. POJO preserving absence of values

```java
package com.example.member;

import java.math.BigDecimal;

public class MemberView {
    private Long id;
    private Integer age;
    private Boolean enabled;
    private BigDecimal creditLimit;

    public MemberView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Integer getAge() {
        return age;
    }

    public void setAge(Integer age) {
        this.age = age;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }
}
```

### 3.3. Mapper and `resultMap`

```java
package com.example.member;

import org.apache.ibatis.annotations.Param;

public interface MemberMapper {
    MemberView findById(@Param("id") Long id);
}
```

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.member.MemberMapper">
    <resultMap id="memberViewResult"
               type="com.example.member.MemberView"
               autoMapping="false">
        <id column="id" property="id"/>
        <result column="age" property="age"/>
        <result column="enabled" property="enabled"/>
        <result column="credit_limit" property="creditLimit"/>
    </resultMap>

    <select id="findById" resultMap="memberViewResult">
        SELECT id, age, enabled, credit_limit
        FROM member
        WHERE id = #{id}
    </select>
</mapper>
```

When reading sample data with the registered Mapper:

| ID | `age` | `enabled` | `creditLimit` |
| --- | --- | --- | --- |
| `101` | `null` | `null` | `null` |
| `102` | `0` | `false` | Zero value |
| `103` | `25` | `true` | `1500000.00` |

With a fresh JavaBean whose wrapper properties default to `null`, typical configuration preserves this distinction. We will examine whether setters are called in the next section.

## 4. What Happens If Primitives Are Used?

Suppose the same results are mapped into a POJO with:

```java
private Long id;
private int age;
private boolean enabled;
```

Without custom field initializers, both rows can lead to the same observable state:

```text
SQL: age = NULL, enabled = NULL
Java: age = 0, enabled = false

SQL: age = 0, enabled = false
Java: age = 0, enabled = false
```

The application no longer knows whether the member has not provided an age or has an age of `0`. Nor does it know whether the notification preference is unrecorded or actively turned off.

If the POJO has an initializer:

```java
private int age = -1;
```

an `age = NULL` column may leave `-1` intact because MyBatis does not assign `null` to primitive properties. So do not rely on a rigid claim that `NULL` always becomes `0` in every POJO.

A default value is only safe when it is genuinely part of the business contract. If `0` means "no data" in one layer while meaning literal zero in another, the data's meaning has been corrupted.

## 5. `callSettersOnNulls`: Calling Setters for `null` Values

MyBatis has the setting:

```xml
<settings>
    <setting name="callSettersOnNulls" value="true"/>
</settings>
```

The core default is `false`. This setting controls whether setters or corresponding assignment operations are invoked when the read value is `null`.

### 5.1. When left at default `false`

With a fresh POJO:

```java
private Integer age;
```

if SQL returns `NULL` and the setter is skipped, the property remains `null`. Hence in many simple examples, toggling this setting produces no visible difference.

However, with an initializer:

```java
private Integer age = 18;
```

when SQL returns `NULL`, skipping the setter can preserve `18`. The application will see a default age even though the database has no age recorded.

### 5.2. When set to `true`

With a wrapper property that accepts `null`, MyBatis can invoke the setter with `null`, overwriting the initialized value.

```java
public void setAge(Integer age) {
    this.age = age;
}
```

If SQL returns `NULL`, the resulting property can be reset to `null` instead of retaining `18`.

However, this setting **does not allow assigning `null` to `int` or `boolean`**. Primitive types still lack a `null` state, and assigning `null` to primitive properties is not performed this way.

### 5.3. The setting is not a substitute value

`callSettersOnNulls` does not mean:

```text
NULL -> 0
NULL -> false
NULL -> a default object
```

Nor does it verify that all required columns have values. It governs one part of result assignment behavior, without altering SQL `NULL` semantics.

If a setter has side effects, enabling the setting also changes when those side effects run. For persistence DTOs, simple setters usually keep behavior easier to reason about.

### 5.4. Spring Boot

When using MyBatis Spring Boot Starter with the corresponding config path:

```yaml
mybatis:
  configuration:
    call-setters-on-nulls: true
```

If the project manages settings via a dedicated MyBatis config file, place the setting on the config path the application actually uses. What matters is that the value belongs to the `Configuration` of the exact `SqlSessionFactory` executing the Mapper.

## 6. Reading Wrapper Types Properly in Business Code

Wrapper types preserve `null`, but callers must also handle that state.

### 6.1. Avoid unintended unboxing

```java
Integer age = member.getAge();
int value = age;
```

If `age == null`, the auto-unboxing above throws a `NullPointerException`.

This condition carries the same risk:

```java
if (member.getAge() > 18) {
    // ...
}
```

Express the policy explicitly:

```java
Integer age = member.getAge();

if (age == null) {
    showAgeNotProvided();
} else if (age > 18) {
    showAdultInformation();
}
```

### 6.2. `Boolean` can have three states

The statement:

```java
if (member.getEnabled()) {
    // ...
}
```

also unboxes `Boolean` and can throw an error if the value is `null`.

If the contract only requires acting when the value is definitely `true`:

```java
if (Boolean.TRUE.equals(member.getEnabled())) {
    sendNotification();
}
```

This folds `null` and `false` into the non-sending branch. Use it only when that is the intended policy. If you must distinguish "not chosen" from "disabled", write three distinct branches:

```java
Boolean enabled = member.getEnabled();

if (enabled == null) {
    requestPreference();
} else if (enabled) {
    sendNotification();
} else {
    skipNotification();
}
```

Methods like `showAgeNotProvided` and `requestPreference` are illustrative domain actions, not MyBatis APIs.

## 7. Scalar Results Differ from a Primitive Property in a POJO

Consider a query reading only age:

```java
Integer findAge(@Param("id") Long id);
```

```xml
<select id="findAge" resultType="java.lang.Integer">
    SELECT age
    FROM member
    WHERE id = #{id}
</select>
```

The method can return `null` when the value is SQL `NULL`. It can also return `null` when no row matches. If business logic must distinguish these two cases, return a DTO with a non-null ID and a nullable age, or query with another contract capable of representing row existence.

If you change the signature to:

```java
int findAge(@Param("id") Long id);
```

then a `null` result cannot become an `int` return value. In core MyBatis, this can cause a binding error because the Mapper returns a primitive while the result is `null`; do not expect it to return `0` automatically.

Important distinction:

| Situation | Meaning |
| --- | --- |
| Unassigned `int` field in a JavaBean | The field can keep the object's default value |
| Mapper method returns `int` but result is `null` | There is no object holding a field to keep a default; the return contract cannot accept `null` |

Therefore, do not use observations from a POJO to extrapolate behavior to all scalar-returning methods.

## 8. `COUNT`, `SUM`, and Default Values in SQL

A query counting total members without `GROUP BY`:

```sql
SELECT COUNT(*)
FROM member
WHERE enabled = TRUE;
```

still returns one row with count `0` when no members match. This fits a numeric type capable of holding the count.

However, a sum can return `NULL` when there are no values to aggregate:

```sql
SELECT SUM(credit_limit)
FROM member
WHERE enabled = TRUE;
```

If you need to represent "no data to calculate", you can receive the nullable result as `BigDecimal`.

If the business contract defines an empty sum as zero, express it explicitly in SQL:

```sql
SELECT COALESCE(SUM(credit_limit), 0)
FROM member
WHERE enabled = TRUE;
```

`COALESCE` is a decision that changes the query result. It is not merely a trick to eliminate `null` in MyBatis.

Nor should you mechanically write:

```sql
SELECT COALESCE(age, 0) AS age
FROM member;
```

if an unprovided age must differ from an age of zero. A substitution that reads cleanly at the technical layer can still corrupt business semantics.

The SQL expression's result type and driver conversion capability must also be considered, especially for monetary amounts and aggregations.

## 9. No Rows Differs from an All-`NULL` Row

The following three cases are distinct:

```text
A. No rows satisfy WHERE
B. Row exists, but the projection consists only of NULL values
C. Row exists, ID has a value and some domain columns are NULL
```

MyBatis has the setting:

```xml
<setting name="returnInstanceForEmptyRow" value="true"/>
```

This setting controls whether an object instance is returned when all mapped columns of a row are `NULL`. The core default is `false`, so a row with no mapped non-null values can lead to a `null` object result in applicable scenarios.

Distinguish this from `callSettersOnNulls`:

| Setting | Question it addresses |
| --- | --- |
| `callSettersOnNulls` | Should `null` values be assigned to reference properties? |
| `returnInstanceForEmptyRow` | Should a row instance be retained when no mapped value is non-null? |

`returnInstanceForEmptyRow` does not create rows when SQL returns none. Nor does it turn a `NULL` scalar result into a valid integer.

In object queries with an identifier, also selecting the non-null ID column usually makes the existence contract clearer:

```sql
SELECT id, age, enabled
FROM member
WHERE id = ?;
```

If ID `101` is found, the object represents an existing member with unrecorded age and status. You do not need a fake age value to prove the object exists.

## 10. `LEFT JOIN` Can Introduce Nullability Even for `NOT NULL` Columns

Suppose the `address` table has `city NOT NULL`, yet a member might not have an address:

```sql
SELECT m.id AS member_id,
       a.id AS address_id,
       a.city AS address_city
FROM member m
LEFT JOIN address a ON a.member_id = m.id;
```

If the member has no address, columns on side `a` in the join result are `NULL`. This does not contradict `address.city NOT NULL`: there is no address row on the joined side to supply a value.

Therefore, choose Java types based on the nullability of the **query result**, not solely on a standalone column's schema definition.

With a flat projection, `addressId` should be `Long` when an address may be absent. With nested objects, you can specify the presence condition via an identifier column:

```xml
<association property="address"
             javaType="com.example.member.AddressView"
             notNullColumn="address_id"
             autoMapping="false">
    <id column="address_id" property="id"/>
    <result column="address_city" property="city"/>
</association>
```

This snippet sits inside an appropriate root `resultMap`, assuming `AddressView` has `id` and `city` and the root object has an `address` property.

Do not use `COALESCE(a.id, 0)` just to avoid `NULL` if `0` would make the application think an address exists. Determining whether a related object exists is part of relationship mapping, not just value substitution.

## 11. Dynamic SQL Must Preserve `false` and `0`

A filter DTO might use:

```java
private Boolean enabled;
private Integer minimumAge;
```

Where `null` means do not apply the filter, while `false` or `0` are real filter values.

Configuration matching that intent:

```xml
<where>
    <if test="enabled != null">
        enabled = #{enabled}
    </if>
    <if test="minimumAge != null">
        AND age &gt;= #{minimumAge}
    </if>
</where>
```

Do not use a condition that only tests boolean truthiness if you want to filter by `false` too:

```xml
<if test="enabled">
    enabled = #{enabled}
</if>
```

The branch above can skip the condition when a user explicitly asks for `false`.

Similarly, do not treat every zero numeric value as "not entered" if `0` is valid data.

If `null` means "find rows where the column is NULL", that is a different contract from "skip the filter." Express it explicitly with the SQL `IS NULL` condition and appropriate input data. The expression:

```sql
age = NULL
```

is not the way to test SQL `NULL`. Passing `null` to `age = #{age}` also does not automatically convert the equals operator into `IS NULL`.

## 12. Write-Side `NULL` Configuration Does Not Determine Read-Side `NULL` Handling

When writing data, you may encounter:

```xml
#{age,jdbcType=INTEGER}
```

or the `jdbcTypeForNull` setting in MyBatis configuration. These relate to how a Java `null` parameter is bound into a JDBC statement.

Do not infer that declaring `jdbcType` will turn SQL `NULL` into `0`, or make `int` capable of holding `null` when reading results.

Problem groups to keep separate:

| Group | Question |
| --- | --- |
| Input parameters | Which JDBC type does the driver need to know when binding `null`? |
| Query results | Which Java type can preserve the value or the absent-value state? |
| Partial updates | Does `null` mean do not update or explicitly clear the column value? |

An update DTO having only `Integer age` is sometimes insufficient to distinguish "did not send age field" from "sent age as null." If business logic needs both, include presence metadata or an appropriate request structure. That is update-contract design, not toggling a read-side setting.

## 13. `Map` and the Presence of `null` Keys

For `Map<String, Object>` results, distinguish:

```text
No key age
Key age present with value null
```

When `callSettersOnNulls` is `false`, assigning a `NULL` column value into a Map can be skipped. With `true`, the Map can receive that key with value `null` per the corresponding mapping mechanism.

Example check:

```java
boolean hasAgeColumn = row.containsKey("age");
Object ageValue = row.get("age");
```

Calling `get("age")` alone does not distinguish an absent key from a key whose value is `null`.

Actual key names also depend on column labels and driver behavior. If a strict data contract is needed, a DTO with explicit properties is usually easier to read and test than an arbitrary Map.

## 14. Diagnosing `NULL`-Related Bugs

| Symptom | What to inspect |
| --- | --- |
| SQL `NULL` appears as `0` in POJO | Is the property primitive and keeping its default? |
| Wrapper property has a default despite SQL `NULL` | Initializer/constructor and `callSettersOnNulls` |
| `NullPointerException` in business condition | Auto-unboxing nullable `Integer` or `Boolean` |
| Mapper returns primitive and fails on no data | Scalar `null` result incompatible with return signature |
| Result object is `null` even though row exists | All-`NULL` projection, actual mapping, and `returnInstanceForEmptyRow` |
| `NOT NULL` column still becomes `null` in DTO | `LEFT JOIN`, SQL expression, or broken mapping |
| Filtering `enabled=false` has no effect | Is the `<if>` condition dropping `false`? |
| Map lacks key for a nullable column | Null-assignment behavior, column label, and related setting |
| Column has data yet property stays `null` | Alias, `resultMap`, auto-mapping, and data type; do not assume SQL `NULL` |

Do not use `COALESCE` to hide an uninvestigated mapping error. First confirm whether SQL actually returned `NULL`, or whether MyBatis simply failed to assign the column to the property.

Caching does not restore nullability lost by choosing primitive types. A custom `TypeHandler` must also preserve or convert `NULL` under a clear contract; do not silently turn unknown data into zero implicitly.

## 15. Testing to Preserve Data Semantics

A good test needs data covering `NULL`, `0`, `false`, and normal values.

With the lesson's fixture, JUnit assertions can be:

```java
MemberView unknown = mapper.findById(101L);
assertNotNull(unknown);
assertNull(unknown.getAge());
assertNull(unknown.getEnabled());
assertNull(unknown.getCreditLimit());

MemberView zero = mapper.findById(102L);
assertEquals(Integer.valueOf(0), zero.getAge());
assertEquals(Boolean.FALSE, zero.getEnabled());
assertEquals(0, zero.getCreditLimit().compareTo(BigDecimal.ZERO));

MemberView known = mapper.findById(103L);
assertEquals(Integer.valueOf(25), known.getAge());
assertEquals(Boolean.TRUE, known.getEnabled());

assertNull(mapper.findById(999L));
```

The snippet requires a real Mapper, fixtures, and the test suite's `SqlSession` lifecycle or Spring context. For decimals, the example uses `compareTo` to check zero value without depending on scale differences.

If a project relies on specific behaviors, add tests for:

- Properties with initializers when SQL returns `NULL`.
- `callSettersOnNulls` on the exact factory.
- Nullable scalar results and primitive-returning methods.
- All-`NULL` projections under the active empty-row setting.
- `LEFT JOIN` finding no related object.
- Filtering with `false` and `0` in dynamic SQL.

Mocking a Mapper cannot prove how `NULL` is read from JDBC. Use integration tests when these details must be guaranteed against the target driver and database engine.

## 16. Practice Exercises

1. Create the table and three sample rows.
2. Read via `MemberView` using wrapper types and record the differences among IDs `101`, `102`, and `103`.
3. Create an equivalent POJO using `int age` and `boolean enabled`; observe the lost information.
4. Test initializer `Integer age = 18` when SQL returns `NULL`, comparing appropriate `callSettersOnNulls` settings.
5. Add a scalar age query to distinguish `Integer` and `int` contracts.
6. Write a sum query using `SUM`, deciding clearly when to preserve `NULL` and when to use `COALESCE`.
7. Add a `Boolean enabled` filter and verify a `false` request still appears in SQL.

You finish the lesson when you can explain why choosing wrapper types is only the first step: SQL, mapping, and calling code must all work together to preserve the meaning of an absent value.

## 17. Key Takeaways

- Primitive types cannot represent `null`; wrapper types preserve the difference between absent data and `0` or `false`.
- A default value on a POJO does not mean the database supplied that value.
- `callSettersOnNulls` controls assigning `null` to nullable types; it does not make primitives nullable.
- Primitive scalar results and primitive properties inside POJOs behave differently when data is `null`.
- `COALESCE` is a data-contract decision, not merely an error-avoidance trick.
- Nullability must be evaluated on the actual projection, especially with `LEFT JOIN` and aggregations.
- Tests must cover `NULL`, zero, boolean false, and normal values.