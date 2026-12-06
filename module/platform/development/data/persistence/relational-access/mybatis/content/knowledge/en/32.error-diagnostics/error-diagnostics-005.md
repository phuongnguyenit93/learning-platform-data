# Duplicate Mapped Statement or ResultMap

In MyBatis, SQL statements and result-mapping rules are both registered under an identifier. When two declarations try to occupy the same identifier within a single `Configuration`, MyBatis usually aborts initialization rather than silently picking one. This is a protective mechanism: if arbitrary overrides were allowed, the same mapper call could run different SQL depending on resource loading order.

This lesson belongs to the **Error Diagnostics** chapter of the **MYBATIS** module. The goal is to distinguish `mapped statement` collisions, `resultMap` collisions, short-name ambiguity, and Spring mapper-registration errors—fixing the true configuration source rather than merely renaming identifiers so the application starts.

## 1. How does MyBatis identify a declaration?

### 1.1. Namespace combined with id

In an XML mapper:

```xml
<mapper namespace="com.example.user.UserMapper">
  <resultMap id="userResult" type="com.example.user.User">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
  </resultMap>

  <select id="findById" resultMap="userResult">
    SELECT id, name
    FROM app_user
    WHERE id = #{id}
  </select>
</mapper>
```

Two fully qualified identifiers are produced:

| Declaration kind | Fully qualified identifier |
| --- | --- |
| Mapped statement | `com.example.user.UserMapper.findById` |
| Result map | `com.example.user.UserMapper.userResult` |

`select`, `insert`, `update`, and `delete` all share the mapped statement registry. Thus, `<select id="save">` and `<update id="save">` in the same namespace still collide; the SQL operation kind does not add another segment to the identifier.

Mapped statements and result maps live in separate registries. Therefore, `<select id="userResult">` and `<resultMap id="userResult">` do not collide with each other merely by sharing a name. Still, using names that reflect their roles makes errors faster to read.

### 1.2. Scope is a single Configuration

Uniqueness is enforced within a single `org.apache.ibatis.session.Configuration`, typically attached to one `SqlSessionFactory`. Two independent applications, or two factories with genuinely separate configurations, may use the same mapper identifiers.

In multi-datasource applications, the issue often lies in each factory mistakenly receiving the same resource set or sharing a configuration modified multiple times. Creating another factory is not a sound fix for conflicts when data-access boundaries have not been cleanly designed.

## 2. Identifying the exact error message type

Exact message text may vary by version and integration layer. Common fragments include:

```text
Mapped Statements collection already contains key
com.example.user.UserMapper.findById
```

```text
Result Maps collection already contains key
com.example.user.UserMapper.userResult
```

Some versions include the resource names holding the old and new declarations. That is valuable evidence for locating the two registration sources.

In Spring Boot, the root error may sit beneath multiple exception layers:

```text
BeanCreationException
  -> error creating SqlSessionFactory
     -> BuilderException or PersistenceException
        -> IllegalArgumentException: ... already contains key ...
```

Do not stop at the line "cannot create bean". Look for the deepest cause naming the registry, full identifier, and involved resources. The error may appear at startup or when MyBatis finishes resolving pending declarations; timing alone does not pinpoint the duplicate source.

| Symptom | Primary meaning | First thing to check |
| --- | --- | --- |
| `Mapped Statements ... already contains key` | Two statement declarations share an identifier | XML, SQL annotations, loaded resources |
| `Result Maps ... already contains key` | Two result map declarations share an identifier | `<resultMap>`, `@Results(id=...)`, duplicate XML files |
| Short name `is ambiguous` | Multiple full identifiers share the same trailing name | How the short name is referenced |
| `Invalid bound statement (not found)` | Expected statement was not found | Namespace, id, unloaded resources |
| Spring mapper bean name error | Conflict inside the Spring container | Scan scope and bean names |

The last two rows may occur in the same project, yet they are not synonymous with duplicate entries in MyBatis registries.

## 3. Causes of duplicate mapped statements

### 3.1. Two statements with the same id in the same namespace

Incorrect example:

```xml
<mapper namespace="com.example.user.UserMapper">
  <select id="findById" resultType="com.example.user.User">
    SELECT id, name FROM app_user WHERE id = #{id}
  </select>

  <select id="findById" resultType="com.example.user.User">
    SELECT id, name FROM app_user WHERE id = #{userId}
  </select>
</mapper>
```

Different parameter names, result types, or SQL content do not give two statements distinct identifiers. Both register `com.example.user.UserMapper.findById`.

If they serve the same business operation, keep one canonical declaration. If they serve two different operations, give them distinct names and adjust methods accordingly, such as `findById` and `findActiveById`.

Two different XML files can cause this exact same error if they share the same namespace and id. File names and directories are not part of the statement key.

### 3.2. Declaring SQL in both XML and annotations

Interface:

```java
package com.example.user;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select("SELECT id, name FROM app_user WHERE id = #{id}")
    User findById(@Param("id") long id);
}
```

If XML also contains:

```xml
<mapper namespace="com.example.user.UserMapper">
  <select id="findById" resultType="com.example.user.User">
    SELECT id, name FROM app_user WHERE id = #{id}
  </select>
</mapper>
```

Both sources attempt to register the same statement. Choose one owner for `findById`'s SQL:

- Keep XML: remove the SQL annotation on the method, keeping parameter annotations such as `@Param`.
- Keep annotation: remove the corresponding SQL statement from XML.

One mapper may use XML for one method and annotations for another. What must be avoided is both sources defining the same identifier. Provider annotations like `@SelectProvider` and `@InsertProvider` also create mapped statements and must be checked when searching for duplicates.

### 3.3. Overloaded methods do not create distinct statement identifiers

Unsuitable example:

```java
public interface UserMapper {
    @Select("SELECT id, name FROM app_user WHERE id = #{id}")
    User find(@Param("id") long id);

    @Select("SELECT id, name FROM app_user WHERE email = #{email}")
    User find(@Param("email") String email);
}
```

The Java signatures differ, yet both annotations register statements by the method name `find`, not by full signature. The result is a collision on `com.example.user.UserMapper.find`.

Fix with descriptive names:

```java
public interface UserMapper {
    User findById(@Param("id") long id);
    User findByEmail(@Param("email") String email);
}
```

If there is only one XML statement named `find`, having overloaded methods does not necessarily produce duplicate registrations. However, they all point to one id, easily causing confusion over parameter types and behavior. Do not use overloading to represent distinct SQL statements.

### 3.4. Same resource pulled in through multiple loading paths

Situations to inspect:

- An XML file is declared both in `<mappers>` of the MyBatis config and in the factory's `mapperLocations`.
- An overly broad resource pattern picks up a duplicate mapper from both the application and a dependency library.
- Stale copies remain in build output or the deployment package.
- Two modules package two different XML files with the same namespace and id.
- Manual factory configuration and auto-configuration overlap, producing an unintended mapper set.

MyBatis tracks already-loaded resources, so not every repeated configuration path is guaranteed to fail. Rely on actual resource identifiers and exception details: two copies or two resources identified differently may enter the same `Configuration`.

Example needing close review:

```yaml
mybatis:
  mapper-locations: classpath*:**/*Mapper.xml
```

This pattern can pull in mappers from dependency JARs. In a suitably structured project, narrow it to a well-managed directory:

```yaml
mybatis:
  mapper-locations: classpath*:/mybatis/user/*.xml
```

The right pattern depends on how the project packages resources. Do not arbitrarily change `classpath*:` to `classpath:` merely to hide a duplicate copy; determine which resource should exist and which is unintended.

`@Mapper` and `@MapperScan` are mechanisms for discovering and registering mappers with Spring. They do not by themselves prove two SQL statements are duplicated. When scans overlap, distinguish bean-name errors, mappers attached to the wrong factory, and duplicate SQL errors in MyBatis.

## 4. Causes of duplicate resultMaps

### 4.1. Two XML resultMaps with the same id

Incorrect example:

```xml
<mapper namespace="com.example.user.UserMapper">
  <resultMap id="userResult" type="com.example.user.User">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
  </resultMap>

  <resultMap id="userResult" type="com.example.user.User">
    <id property="id" column="user_id"/>
    <result property="name" column="user_name"/>
  </resultMap>
</mapper>
```

Two different column layouts still cannot share the same id within one namespace. There are two ways to fix this:

1. Standardize column aliases in SQL to reuse a single result map.
2. Create two result maps with different names when the result shapes genuinely differ.

Example of standardizing column names:

```sql
SELECT user_id AS id, user_name AS name
FROM archived_user
```

Once returning the same `id`, `name` column contract, the SQL above can reuse the original `userResult`. Apply this only when data semantics and property types are compatible.

### 4.2. Repeating @Results with the same id

Declaring `@Results(id = "userResult")` creates a named result map for reuse. You do not need to redeclare that structure on every method.

Incorrect example:

```java
@Select("SELECT id, name FROM app_user WHERE id = #{id}")
@Results(id = "userResult", value = {
    @Result(id = true, property = "id", column = "id"),
    @Result(property = "name", column = "name")
})
User findById(@Param("id") long id);

@Select("SELECT id, name FROM app_user ORDER BY id")
@Results(id = "userResult", value = {
    @Result(id = true, property = "id", column = "id"),
    @Result(property = "name", column = "name")
})
List<User> findAll();
```

Fix by declaring once and referencing it:

```java
package com.example.user;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.ResultMap;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select("SELECT id, name FROM app_user WHERE id = #{id}")
    @Results(id = "userResult", value = {
        @Result(id = true, property = "id", column = "id"),
        @Result(property = "name", column = "name")
    })
    User findById(@Param("id") long id);

    @Select("SELECT id, name FROM app_user ORDER BY id")
    @ResultMap("userResult")
    List<User> findAll();
}
```

Here, `@Results` defines; `@ResultMap` references. If referencing across namespaces, use the full name of that result map.

A `<resultMap id="userResult">` in XML and an `@Results(id = "userResult")` in the same namespace can also compete for the same key. Pick one place to declare the mapping; at usage sites, reference that mapping as supported by the actual configuration.

### 4.3. Mapping inheritance must use a new id

`extends` lets you reuse a base configuration, but the extended result map still needs its own identifier:

```xml
<resultMap id="userBaseResult" type="com.example.user.User">
  <id property="id" column="id"/>
  <result property="name" column="name"/>
</resultMap>

<resultMap id="userDetailResult"
           type="com.example.user.UserDetail"
           extends="userBaseResult">
  <result property="email" column="email"/>
</resultMap>
```

This example assumes `UserDetail` has compatible `id`, `name`, and `email` properties. Do not reuse `id="userBaseResult"` to express "overriding" the base mapping. `extends` is a mechanism for composing mapping configurations, not permission to register two result maps under the same key.

## 5. Ambiguous short names vs. duplicate full keys

These two statements can coexist:

```text
com.example.user.UserMapper.findById
com.example.order.OrderMapper.findById
```

They have different namespaces. However, calling by short name can be ambiguous:

```java
sqlSession.selectOne("findById", id);
```

Fix with the fully qualified name:

```java
User user = sqlSession.selectOne(
    "com.example.user.UserMapper.findById", id
);
```

With a mapper interface, calling `userMapper.findById(id)` is normally the natural way for MyBatis to determine the corresponding namespace and method.

The same principle applies when referencing result maps across namespaces:

```xml
<select id="findOwner"
        resultMap="com.example.user.UserMapper.userResult">
  SELECT id, name
  FROM app_user
  WHERE id = #{id}
</select>
```

If the error says a short name is ambiguous, adding the namespace can resolve it. If the error says the full key already exists, adding the namespace at the call site does not eliminate the two duplicate declarations.

## 6. Intentional case: databaseId

MyBatis supports selecting statements by database type when `databaseIdProvider` is configured. Therefore, do not conclude every repeated `id` in XML is an error.

```xml
<select id="findRecent" databaseId="postgresql"
        resultType="com.example.user.User">
  SELECT id, name
  FROM app_user
  ORDER BY id DESC
  LIMIT 10
</select>

<select id="findRecent" databaseId="oracle"
        resultType="com.example.user.User">
  SELECT id, name
  FROM app_user
  ORDER BY id DESC
  FETCH FIRST 10 ROWS ONLY
</select>
```

The example assumes the provider returns `postgresql` or `oracle` accordingly. MyBatis selects the declaration matching the current `databaseId`, rather than registering all variants simultaneously as active statements.

Check three things:

- Is `databaseIdProvider` configured and returning the expected value?
- Are there two declarations with the same namespace, same id, and same matching `databaseId`?
- Is there a declaration without `databaseId` acting as a generic fallback?

When both a database-specific match and a version without `databaseId` exist, MyBatis prefers the database-specific version according to its selection rules. Do not delete valid variants just because a search tool detects duplicate `id` strings. This mechanism applies to statements; do not add `databaseId` attributes to `<resultMap>` to resolve mapping conflicts.

## 7. Repeatable diagnostic workflow

### Step 1: Record the identifier and the two suspect sources

Extract from the deepest cause:

```text
Registry type: Mapped Statements
Key: com.example.user.UserMapper.findById
Source A: mapper in application
Source B: mapper from another XML or annotation
```

If the exception shows only one resource, do not conclude that resource contains both declarations. It may simply be the source registered last.

### Step 2: Find every place defining the key

Search by namespace, id, and method name. For mapped statements, check all of:

- `select`, `insert`, `update`, `delete` tags in XML.
- SQL annotations and provider annotations on mapper interfaces.
- Mapper inheritance, overloaded methods, and relevant multi-factory configurations.

For result maps, search for `<resultMap id="...">`, `@Results(id = "...")`, and resource duplicates. `resultMap="..."` or `@ResultMap` are typically usage sites, not places creating new definitions.

### Step 3: Check loading paths and packaged artifacts

Review XML `<mappers>`, `mapperLocations`, Spring Boot configuration, and Java code building `SqlSessionFactory`. Then inspect resources in the build output or deployment package to catch stale files, duplicate JARs, or mappers coming from unexpected modules.

Having only one definition left in source does not prove the runtime classpath holds only one copy. After removing the duplicate source, run a clean build with the project's tooling and re-run to eliminate stale resources.

### Step 4: Choose one owner per identifier

Do not decide based on file loading order. Determine which configuration reflects the right business contract, then:

- Remove repeated declarations when both share the same responsibility.
- Use distinct method and statement names when responsibilities differ.
- Share one result map when result contracts are identical.
- Use separate result maps or mapping inheritance when result shapes differ.
- Narrow the resource set if the error stems from loading scope.

When renaming a namespace or id, update every reference site: mapper interfaces, `SqlSession` calls, nested selects, `resultMap`, `extends`, and related tests. Renaming one end while forgetting the other turns a duplicate error into a missing-declaration error.

### Step 5: Verify behavior after startup

Successful initialization proves only that no collision blocked startup. Run a representative query to confirm the remaining statement is the intended one and maps data accurately.

For the `UserMapper` case, verify at least:

1. The factory and mapper are created successfully.
2. `findById` returns the right user for a prepared id.
3. `findAll` preserves the ordering specified by SQL and maps all properties.
4. With multiple datasources, each mapper uses the right factory and database.
5. If `databaseId` is used, each supported database configuration selects the right variant.

Do not patch `StrictMap`, use reflection to overwrite keys, or rely on loading order. Those approaches mask the conflict source and make behavior unpredictable.

## 8. Complete XML example after fixing

Assume `com.example.user.User` has properties `Long id`, `String name`, a no-arg constructor, and appropriate getters/setters.

The interface declares only the contract:

```java
package com.example.user;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    User findById(@Param("id") long id);
    List<User> findAll();
}
```

The Mapper XML keeps one mapping and two distinct statements:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.user.UserMapper">

  <resultMap id="userResult" type="com.example.user.User">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
  </resultMap>

  <select id="findById" resultMap="userResult">
    SELECT id, name
    FROM app_user
    WHERE id = #{id}
  </select>

  <select id="findAll" resultMap="userResult">
    SELECT id, name
    FROM app_user
    ORDER BY id
  </select>

</mapper>
```

Three points to keep consistent:

- Namespace matches the fully qualified name of `UserMapper`.
- Each method name corresponds to one statement in that namespace.
- `userResult` is defined once and referenced by multiple statements.

This structure pairs MyBatis's explicit SQL authoring with a clear mapping contract. If transactions, caching, batching, or Spring Boot integration are added later, those mechanisms still rely on consistent mapper identifiers; they do not resolve definition conflicts for you.

## 9. Real-world scenario: upgrading a shared library

A service started normally before upgrading a shared data-access library version. After the upgrade, the application reports a duplicate `com.example.user.UserMapper.findById`.

Investigation shows:

1. The application has `mybatis/user/UserMapper.xml`.
2. The new library version also packages a mapper with the same namespace and id.
3. The pattern `classpath*:**/*Mapper.xml` collects both.

Renaming the id in the application XML might eliminate the registration error, yet breaks the contract with the interface method. The proper fix is to decide who owns the mapper: if the application owns it, exclude the library resource from the loading scope or fix packaging; if the library owns it, remove the duplicate in the application and follow the library's contract. If the two mappers serve different responsibilities, separate the namespaces and interfaces clearly.

After fixing, inspect both the actual packaged artifact and a representative query. That provides proof the root cause has been eliminated and the application runs the right SQL.

## 10. Self-check

- Why can two statements in differently named files still collide?
- Why don't different `@Param` annotations distinguish two overloaded methods with the same name?
- When should `@ResultMap` be used instead of redeclaring `@Results`?
- Why is `findById is ambiguous` different from a full key already existing?
- When `databaseId` is present, what must be checked before deleting a statement sharing an id?
- Why is a successful startup after changing a resource pattern not sufficient proof that the right query runs?

The core answer is that MyBatis manages definitions by key within the scope of a single configuration. Locate the exact key, the exact registration sources, and the rightful owner; then verify with real SQL and real data.