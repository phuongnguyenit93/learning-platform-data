# No Matching Getter or Setter Found for Property

MyBatis needs to read Java properties when building SQL and binding parameters, and also needs to instantiate objects and write data when mapping results. If a property name in the mapper does not match the actual object structure, errors can surface as "no getter", "no setter", or "could not set property".

This lesson belongs to the **Error Diagnostics** chapter of the **MYBATIS** module. The goal is to determine which object MyBatis is reading or writing, distinguish SQL column names from Java property names, and fix property paths in the Mapper, dynamic SQL, `resultMap`, or generated-key configuration.

## 1. Two directions of property access

A mapper call has two primary processing directions:

```text
Input object
  -> read properties
  -> build dynamic SQL and bind JDBC parameters
  -> database
  -> read ResultSet
  -> instantiate object and write result properties
```

Additionally, an insert operation may write a generated key back onto the input object. Thus, a setter error does not necessarily belong to a `SELECT` query.

| Usage location | What MyBatis typically needs to do | Example |
| --- | --- | --- |
| `#{user.name}` | Read input property to bind parameter | Read `name` of parameter `user` |
| `<if test="filter.active != null">` | Evaluate expression on input | Read `active` of `filter` |
| `<result property="displayName" column="display_name"/>` | Write result onto object | Assign column to Java property |
| `keyProperty="user.id"` | Write generated key back to input | Assign id after insert |
| Constructor mapping | Pass values into constructor | Initialize immutable object |

To fix quickly, identify the access direction first. Adding a setter to a result DTO will not fix an incorrect parameter path in `#{...}`.

## 2. Property in a mapper is a Java property name

Suppose the Java class has:

```java
public class User {
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

The property name is `displayName`, not `getDisplayName`, `setDisplayName`, or `display_name`.

Correct references:

```xml
#{displayName}
```

```xml
<result property="displayName" column="display_name"/>
```

Error-prone references:

```xml
#{getDisplayName}
```

```xml
<result property="display_name" column="display_name"/>
```

In a `resultMap`, `property` belongs to the Java model; `column` belongs to the SQL result set. The two sides can have different names connected by explicit mapping.

`mapUnderscoreToCamelCase` assists automatic mapping of column names such as `display_name` to `displayName`. It does not rewrite parameter names like `#{display_name}` to `#{displayName}`, does not rename properties in dynamic SQL expressions, and cannot make a nonexistent Java property appear.

Property names are case-sensitive in many access paths. Do not rely on flexible name lookup in one auto-mapping mechanism to conclude that all property references are case-insensitive.

## 3. "No getter" does not always mean a getX method is missing

MyBatis has reflection and wrapper classes for working with beans, fields, maps, and other object types. For ordinary beans, reflection may fall back to field access when no suitable accessor exists, depending on class structure and runtime accessibility.

Therefore, avoid two extreme conclusions:

- "Without declared getters/setters, MyBatis definitely cannot run."
- "MyBatis can access fields, so DTOs never need clear access contracts."

When a missing-getter message appears, the real meaning is that MyBatis could not resolve a valid read path for that property name on the object type being processed. The cause can be a misspelled name, wrong object, wrong path, or incompatible accessor structure.

Using explicit JavaBean accessors is a readable, verifiable choice for mutable DTOs. For immutable objects, design constructor mapping instead of relying on reflective field mutation.

## 4. Reading the message to know which object is accessed wrongly

Common message fragments:

```text
There is no getter for property named 'userName' in 'class com.example.User'
```

```text
There is no setter for property named 'display_name' in 'class com.example.User'
```

```text
Could not set property 'id' of 'class com.example.User' with value ...
```

The third message is not synonymous with a missing setter. It can also be caused by a type mismatch, invalid value, or code inside the setter throwing an exception.

Record at least four pieces of information:

1. The property name or path that failed.
2. The Java class MyBatis was actually accessing.
3. The statement or mapper involved.
4. Any deeper cause, if present.

If you think the mapper receives `UserFilter` yet the error mentions `Long`, prioritize investigating the parameter shape. If the error mentions a different DTO than expected, check `resultType`, `resultMap`, type aliases, and the method's generic return type.

In Spring Boot, this exception may be wrapped by a data-access or service error. Follow the cause down to `ReflectionException`, expression evaluation errors, or the actual exception from a setter or constructor.

## 5. Parameter shape determines the property path

### 5.1. A single bean without @Param

Interface:

```java
User find(UserFilter filter);
```

If `UserFilter` has property `email`, the usual reference is:

```xml
WHERE email = #{email}
```

The Java variable name `filter` in the signature does not automatically create a mandatory `filter` prefix when passing a single ordinary bean without `@Param`.

Using `#{filter.email}` when the root object itself is `UserFilter` causes the engine to look for a `filter` property inside `UserFilter`. If that property does not exist, an error occurs even when the class has a completely valid `getEmail()` getter.

### 5.2. A single bean with @Param

Interface:

```java
User find(@Param("filter") UserFilter filter);
```

Now use the declared name:

```xml
WHERE email = #{filter.email}
```

The path has two steps:

```text
parameter named filter -> email property of UserFilter
```

If `@Param("filter")` was just added to the interface without changing XML from `#{email}` to `#{filter.email}`, the error may shift to parameter not found. Both ends of the contract must be updated.

### 5.3. Multiple parameters

Use explicit names:

```java
List<User> search(
    @Param("filter") UserFilter filter,
    @Param("limit") int limit
);
```

XML:

```xml
WHERE email = #{filter.email}
```

`#{limit}` is an independent parameter; `#{filter.limit}` is only valid if the bean itself has a `limit` property and you intend to read it.

MyBatis has default naming rules and can use actual parameter names depending on settings and compilation info. With multiple parameters, `@Param` prevents paths from depending on those details.

### 5.4. Scalar parameters and Maps

A scalar parameter such as `Long` is not a DTO containing an `id` property. For a single simple parameter, MyBatis can bind the value directly through a TypeHandler. Thus, do not infer that every name appearing in `#{...}` for a scalar proves a matching property exists.

To keep the contract clear, use:

```java
User findById(@Param("id") long id);
```

```xml
WHERE id = #{id}
```

With a `Map`, path segments are typically map keys, not JavaBean getters. A missing key may return `null` or raise an error depending on map/wrapper type and context. Do not add getters to a DTO to fix a misspelled map key.

## 6. Dynamic SQL and foreach can change the object being read

### 6.1. if expressions must match parameter names

```java
List<User> search(@Param("filter") UserFilter filter);
```

XML:

```xml
<select id="search" resultMap="userResult">
  SELECT id, display_name
  FROM app_user
  <where>
    <if test="filter != null and filter.displayName != null">
      display_name = #{filter.displayName}
    </if>
  </where>
</select>
```

Two places must stay consistent: the `test` expression and the `#{...}` placeholder. Fixing one while forgetting the other can cause errors only on certain input branches.

A `null` check handles the case where the object has no value. It does not fix a misspelled property name. For example, `filter.dispayName` remains a property contract error despite the `filter != null` guard.

### 6.2. item in foreach is a different object

Interface:

```java
int insertMany(@Param("users") List<User> users);
```

Illustrative XML for a database supporting multi-row insert syntax:

```xml
<insert id="insertMany">
  INSERT INTO app_user (display_name)
  VALUES
  <foreach collection="users" item="user" separator=",">
    (#{user.displayName})
  </foreach>
</insert>
```

Inside the loop, `user` is a single `User` element, whereas `users` is the list. `#{users.displayName}` tries to read the property from the wrong object. If the actual elements of the list turn out to be a different type than expected, an error can occur here as well.

Do not fix this by changing all names to `list` or `item` based on an example found elsewhere. The right names must match `@Param`, `collection`, and `item` of the running mapper.

## 7. Setter errors in resultMap

Suppose a DTO has property `displayName`, yet the mapping writes:

```xml
<resultMap id="userResult" type="com.example.user.User">
  <id property="id" column="id"/>
  <result property="userName" column="display_name"/>
</resultMap>
```

If `User` has no write path for `userName`, an error can surface when building or using the mapping, depending on what metadata needs resolution. Fix with the right Java name:

```xml
<result property="displayName" column="display_name"/>
```

Further cases to check:

| Situation | Fix direction |
| --- | --- |
| Misspelled property | Synchronize the name with the Java model |
| Mapper uses the wrong DTO | Fix `type`, `resultType`, type alias, or method signature |
| Immutable DTO | Use appropriate constructor mapping |
| Nested association uses wrong type | Check the child object type and nested mapping |
| Column returns different type than expected | Fix SQL, Java type, or TypeHandler per data contract |
| Setter throws an exception | Read the cause and handle the condition the setter requires |

`javaType` or `jdbcType` do not create a nonexistent setter. Those attributes supply type metadata for mapping; they do not fix property names.

## 8. A setter exists yet assignment still fails

### 8.1. Inconsistent accessor signatures

An easy-to-follow pair is:

```java
public Long getId() {
    return id;
}

public void setId(Long id) {
    this.id = id;
}
```

If the getter returns `Long` while the setter takes an unrelated type, or there are overloaded setters that are ambiguous to resolve, reflection may fail to identify a consistent access path.

Prefer one clear getter/setter pair per property. If overloading is forced by another design requirement, verify which property type MyBatis recognizes and whether JDBC values can convert to that type.

For booleans, name according to bean conventions—for example, field `active` paired with `isActive()` and `setActive(boolean)` for primitives. Do not assume a field named `isActive` yields the same property name across all accessor generators.

Acronyms such as `URL` also have specific JavaBean capitalization rules. Check the compiled accessors and align the mapper's property name rather than guessing from field names.

### 8.2. Setter contains validation logic and rejects data

```java
public void setAge(int age) {
    if (age < 0) {
        throw new IllegalArgumentException("age must be non-negative");
    }
    this.age = age;
}
```

If the database returns `age = -1`, the wrapper may say it cannot set property `age`. The setter exists, yet the logic inside the setter fails. Adding another setter or renaming the mapping would obscure the issue.

Determine whether the data is invalid, the Java model is stricter than the database contract, or the SQL selects the wrong value. Reflection exceptions may wrap the failure in `InvocationTargetException`; read the cause to see the actual `IllegalArgumentException`.

### 8.3. Primitives and null

`int` cannot represent `null`; `Integer` can. When a column allows `NULL`, choose the Java type according to business semantics. MyBatis has specific rules for invoking setters on null values, and settings like `callSettersOnNulls` do not turn primitives into nullable types.

Do not treat every default value `0` or `false` as proof of valid mapping. The value might never have been assigned or the setter might not have been called on the null branch. Check both returned data and DTO structure.

## 9. Generated keys are a write path into the parameter

Interface:

```java
int insert(@Param("user") User user);
```

Illustrative XML, assuming the database and driver support retrieving generated keys under this configuration:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="user.id">
  INSERT INTO app_user (display_name)
  VALUES (#{user.displayName})
</insert>
```

`keyProperty` is the Java property path receiving the generated key. With a parameter named `user`, the full path `user.id` specifies the target object to update.

Errors to distinguish:

- Could not find parameter `user`.
- `User` object lacks a valid write path for `id`.
- Generated key type is incompatible with `id`.
- Driver/database did not return keys as expected.
- `keyColumn` is required in a specific configuration but was not specified accurately.

Renaming the database column does not automatically fix a `keyProperty` path. Conversely, adding a setter for `id` does not solve a driver not returning generated keys.

For immutable objects, design an explicit way to receive the id, such as a query returning the appropriate data or constructing a new object from results as supported by the database and MyBatis version. Do not assume key-writeback works by mutating every object kind.

## 10. Constructor mapping for immutable objects

An immutable DTO may intentionally have no setters:

```java
package com.example.user;

public final class UserView {
    private final Long id;
    private final String displayName;

    public UserView(Long id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

It can be mapped using a constructor:

```xml
<resultMap id="userViewResult" type="com.example.user.UserView">
  <constructor>
    <idArg column="id" javaType="java.lang.Long"/>
    <arg column="display_name" javaType="java.lang.String"/>
  </constructor>
</resultMap>
```

This example relies on argument order matching the declared constructor. If mapping by constructor parameter name, ensure compiler configuration, annotations, or bytecode parameter metadata match how that MyBatis version resolves names.

For records or other immutable types, constructor detection depends on the MyBatis version and type structure. The principle remains providing a valid construction path rather than adding setters merely to silence errors while breaking immutability.

## 11. Lombok, generated code, and actual classes at runtime

When using Lombok, the IDE may show expected accessors while the built bytecode or deployed artifact lacks the expected methods. Causes to check include annotation processing, build configuration, stale artifacts, and fluent-style generated accessors.

For example, a fluent accessor like `displayName()` is not identical to a standard JavaBean getter `getDisplayName()` for every reflection tool. Even though MyBatis can use fields in certain cases, do not assume accessor structure is compatible merely because the application compiles.

Check sequence:

1. Identify the exact class named in the error message.
2. Inspect the getters/setters or constructors present in the compiled artifact.
3. Compare names and types against the mapper.
4. Check whether the application is running an old JAR or a duplicate class from a dependency.
5. After fixing, rebuild and test the exact failing mapper.

Do not disable all code generation when the root cause is simply a misspelled property in XML. Conversely, repeatedly editing XML will not help if runtime still loads an old class.

## 12. Consistent end-to-end example

Mutable DTO:

```java
package com.example.user;

public class User {
    private Long id;
    private String displayName;

    public User() {
    }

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
}
```

Mapper interface:

```java
package com.example.user;

import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    User findById(@Param("id") long id);
    int insert(@Param("user") User user);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.user.UserMapper">

  <resultMap id="userResult" type="com.example.user.User">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
  </resultMap>

  <select id="findById" resultMap="userResult">
    SELECT id, display_name
    FROM app_user
    WHERE id = #{id}
  </select>

  <insert id="insert"
          useGeneratedKeys="true"
          keyProperty="user.id">
    INSERT INTO app_user (display_name)
    VALUES (#{user.displayName})
  </insert>

</mapper>
```

This example assumes `app_user.id` is database-generated and the JDBC driver supports generated-key retrieval. The contracts connect cleanly:

| Contract | Matching names |
| --- | --- |
| Search parameter | `@Param("id")` ↔ `#{id}` |
| Insert input bean | `@Param("user")` ↔ `#{user.displayName}` |
| Key target | `keyProperty="user.id"` ↔ `User.setId(Long)` |
| Result column | `display_name` ↔ `property="displayName"` |
| Result property | `displayName` ↔ `User.setDisplayName(String)` |

## 13. Evidence-based fixing workflow

1. Read the deepest cause and record the property name, class, and statement.
2. Identify whether the operation reads parameters, evaluates dynamic SQL, writes results, or assigns generated keys.
3. Sketch out the actual parameter shape from the mapper signature and `@Param`.
4. Match each segment of the property path against the exact object at that segment.
5. On the output side, check columns, aliases, `resultMap`, DTO type, and construction/write path.
6. If the accessor exists, read further for type mismatches or exceptions thrown inside the accessor.
7. Inspect the runtime artifact whenever source code and error messages disagree.
8. Re-run the mapper with representative data and assert actual values, not just the absence of exceptions.

Tests should cover branches with and without dynamic SQL conditions, `NULL` values when allowed by contract, real collection elements, and generated keys if the mapper uses them. These cases exercise property access paths that a single application startup may never trigger.

Getter/setter errors usually signal that a naming or type contract drifted between Java and the mapper. Once the exact object and access direction are identified, the fix is straightforward: align the path, select the right DTO, provide the proper accessor, or use constructor mapping according to the object's design.