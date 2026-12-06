# Linking Statement IDs with Method Names

## 1. Lesson Objectives

In the **Mapper** chapter of the **MYBATIS** module, a Java method must link to the right registered SQL statement. The naming rule is the bridge between both sides: the interface expresses the data access API, while the mapped statement describes the SQL and how parameters and results are handled.

For example, calling `mapper.findById(10L)` does not cause MyBatis to infer a SELECT statement from the method name. MyBatis looks up a statement by the naming rule, then executes the SQL declared for that statement.

Understanding this rule helps you maintain control over writing SQL while keeping Mappers organized consistently. It also helps separate linking errors from `resultMap`, dynamic SQL, TypeHandler, transaction, cache, or batch errors in other parts of the module.

After this lesson, you will be able to:

- Derive the full statement ID from a Mapper interface and method name.
- Write XML matching the interface without confusing namespace, filename, and ID.
- Explain why overloading does not create separate SQL statements per Java signature.
- Distinguish a statement ID from a resultMap ID or SQL fragment ID.
- Verify links and update them properly when refactoring Mappers.

## 2. A Statement ID Consists of Two Parts

For data access methods declared directly on a Mapper interface, the standard rule is:

```text
full statement ID = namespace + "." + method name
```

When using a Mapper interface, the namespace corresponds to the fully qualified name of the interface, including the package.

Example:

```text
Package:        example.persistence
Interface:      UserMapper
Method:         findById
Namespace:      example.persistence.UserMapper
Statement ID:   example.persistence.UserMapper.findById
```

The corresponding XML must contain:

```xml
<mapper namespace="example.persistence.UserMapper">
    <select id="findById" resultType="java.lang.String">
        SELECT display_name
        FROM app_user
        WHERE id = #{id}
    </select>
</mapper>
```

This small XML snippet illustrates linking to a method returning a user's display name as a string. The complete example in a later section will use a `UserRow` object and a dedicated mapping.

Two things must stay synchronized:

1. `namespace` matches the fully qualified name of the Mapper interface.
2. `id` of the statement element matches the method name.

These names must match exactly; do not extrapolate from case-insensitive property lookup that statement IDs are matched case-insensitively as well.

## 3. Similar Names with Different Roles

| Name | Role | Directly Forms Method Link? |
| --- | --- | --- |
| Interface name `UserMapper` with package | Defines the Mapper's namespace | Yes |
| Method name `findById` | Defines the command name part under the standard rule | Yes |
| Filename `UserMapper.xml` | Resource containing SQL declarations | Not directly; can affect resource discovery |
| Table name `app_user` | Database object accessed by SQL | No |
| ID `userRowMap` | Identifies a resultMap | Not a statement to call from a normal method |
| ID `userColumns` | Identifies an SQL fragment used by include | Not a standalone executable statement |
| Parameter name `id` in `@Param` | Name used to fetch values for SQL placeholders | Does not change statement ID |

Filenames are usually matched to the interface for easier organization. However, if an XML resource is loaded explicitly from a different path, the namespace content—not the filename—defines the binding.

Conversely, a wrong filename or location can prevent the XML from being loaded by auto-discovery conventions. In that case, a correctly written namespace inside an unloaded file still will not put the statement into the configuration.

## 4. Complete Example: One Interface, Three Statements

Suppose the `app_user` table has columns `id`, `display_name`, and `status`. Column `id` is the primary key.

### 4.1. Result Object

```java
package example.persistence;

public class UserRow {
    private Long id;
    private String displayName;
    private String status;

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

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

### 4.2. Mapper Interface

```java
package example.persistence;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    UserRow findById(@Param("id") Long id);

    List<UserRow> findByStatus(@Param("status") String status);

    int updateDisplayName(
        @Param("id") Long id,
        @Param("displayName") String displayName
    );
}
```

### 4.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.UserMapper">
    <resultMap id="userRowMap" type="example.persistence.UserRow">
        <id property="id" column="id" />
        <result property="displayName" column="display_name" />
        <result property="status" column="status" />
    </resultMap>

    <sql id="userColumns">
        id, display_name, status
    </sql>

    <select id="findById" resultMap="userRowMap">
        SELECT <include refid="userColumns" />
        FROM app_user
        WHERE id = #{id}
    </select>

    <select id="findByStatus" resultMap="userRowMap">
        SELECT <include refid="userColumns" />
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>

    <update id="updateDisplayName">
        UPDATE app_user
        SET display_name = #{displayName}
        WHERE id = #{id}
    </update>
</mapper>
```

Linked statements:

| Java Method | Full Statement ID | Command Type |
| --- | --- | --- |
| `findById` | `example.persistence.UserMapper.findById` | SELECT |
| `findByStatus` | `example.persistence.UserMapper.findByStatus` | SELECT |
| `updateDisplayName` | `example.persistence.UserMapper.updateDisplayName` | UPDATE |

`userRowMap` and `userColumns` are also scoped within the namespace, but they belong to different configuration groups. You do not add `userRowMap()` or `userColumns()` methods to the interface just because the XML contains those IDs.

The example omits the DataSource, schema, JDBC driver, and factory construction step. These prerequisites along with Mapper loading must be ready before calling the methods.

## 5. From Java Call to Registered Statement

With the call:

```java
UserRow user = mapper.findById(10L);
```

you can trace the steps:

```text
1. Mapper proxy receives the findById method.
2. MyBatis identifies the namespace/interface and method name.
3. Looks up the mapped statement with the corresponding full ID.
4. Resolves argument 10L according to the declared parameter name.
5. Executes SELECT and maps the result using userRowMap.
6. Returns UserRow or null according to data and method contract.
```

If the statement cannot be found at step 3, MyBatis cannot execute SQL for that method yet. Changing setters on `UserRow` or rewriting the WHERE clause will not solve a missing-identifier error.

If the statement is found but `#{id}` has no matching parameter, the error lies in input resolution. That is a different issue from namespace or statement ID.

If parameters bind and then the database reports a missing table, the error has reached the SQL/schema layer. Separating these stages helps avoid changing unrelated configuration.

## 6. Linking by Name, Not Inferring SQL from Name

Names like `findById`, `selectById`, and `loadUser` can all work if XML declares matching IDs. Core MyBatis does not require every SELECT to start with a specific prefix.

For example:

```java
UserRow loadUser(@Param("id") Long id);
```

requires the SQL to be registered under ID `loadUser` in the corresponding namespace, rather than keeping `findById` just because the query still looks up by ID.

The operation type comes from the mapped statement, such as `<select>` or `<update>`, not from the method prefix. A method named `findSomething` linked to an UPDATE causes confusion even if resolution finds the statement.

A readable convention is:

- Read methods describe the target entity or search criteria.
- Write methods describe the specific change.
- Each name has one clear SQL purpose.
- Do not reuse the same name to conceal fundamentally different operations.

## 7. Overloading Does Not Create Different SQL per Java Signature

Java permits:

```java
UserRow find(Long id);
UserRow find(String email);
```

However, the standard statement ID for both ends with `.find`. Parameter type lists are not automatically appended to the ID as `.find(Long)` or `.find(String)`.

Possible consequences include:

- Two methods target the same statement despite different intents.
- SQL annotations on overloaded methods cause identifier conflicts at registration.
- One overload's parameters do not fit the shared SQL.

Instead, rename them to:

```java
UserRow findById(@Param("id") Long id);
UserRow findByEmail(@Param("email") String email);
```

and declare two separate statements `findById` and `findByEmail`.

Even when a single SQL statement appears to serve two overloads, such a design makes reading configuration and refactoring harder to predict. One method name per data access purpose is clearer.

## 8. @Param and Return Type Are Accompanying Contracts

### 8.1. Changing @Param Does Not Change the Statement ID

```java
UserRow findById(@Param("userId") Long id);
```

The statement remains:

```text
example.persistence.UserMapper.findById
```

However, the placeholder must use the declared name:

```xml
WHERE id = #{userId}
```

If the SQL still uses `#{id}`, statement lookup may succeed and then fail on the parameter.

Do not fix this error by changing `<select id="findById">` to `id="userId"`. One identifies the operation, while the other identifies the input value.

### 8.2. Return Type Does Not Create a New ID

Changing from:

```java
UserRow findById(@Param("id") Long id);
```

to another return type does not change the statement ID. However, the return type affects how MyBatis receives and converts results.

For example, a method returning a single `UserRow` does not mean MyBatis automatically picks the first row when SQL returns multiple users. The single-result handler can throw an exception if multiple results are returned.

Similarly, an UPDATE statement declared to return `int` typically represents the affected row count in normal write mode. Changing the return type to `UserRow` does not make MyBatis automatically SELECT the user again after updating.

For batching, write result handling also follows its own rules; do not treat the existence of a statement ID as proof that an immediate return value is a database-confirmed row count.

## 9. Loading XML and Registering Mappers

A statement can only be found if the configuration contains its declaration. A correct namespace inside an unloaded file creates no link.

One option is loading XML resources via the mappers section of the configuration:

```xml
<mappers>
    <mapper resource="example/persistence/UserMapper.xml" />
</mappers>
```

Another option is registering the interface by class:

```xml
<mappers>
    <mapper class="example.persistence.UserMapper" />
</mappers>
```

When registering an interface, MyBatis has a mechanism to look for co-located XML by package and Mapper name convention. If the XML sits outside that convention, an appropriate resource-loading mechanism is needed.

Reading an XML whose namespace points to a Mapper interface can simultaneously register that interface under MyBatis's mechanism. Therefore, both conditions—"interface is known" and "statements are loaded"—can be satisfied via the same configuration path; there is no need to mechanically double-register everything.

With Spring Boot/MyBatis-Spring, interface scanning and XML resource loading must align with the factory in use. A Mapper bean might be injectable while a missing XML resource still prevents a method from finding its statement.

### 9.1. Resource Paths Are Not Source Code Paths

Example standard layout:

```text
src/main/java/example/persistence/UserMapper.java
src/main/resources/example/persistence/UserMapper.xml
```

The resource path when loading is:

```text
example/persistence/UserMapper.xml
```

Not `src/main/resources/example/persistence/UserMapper.xml` in the packaged application classpath.

Filenames and directories must be packaged accurately, especially when deployment environments are case-sensitive. An IDE finding a resource does not replace testing the packaged application.

## 10. SQL Annotations Still Have Statement IDs

An interface using annotations:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserCountMapper {
    @Select("SELECT COUNT(*) FROM app_user WHERE status = #{status}")
    long countByStatus(@Param("status") String status);
}
```

still links by ID:

```text
example.persistence.UserCountMapper.countByStatus
```

The difference is that the SQL declaration source lies in the annotation instead of XML. The proxy still needs the registered statement to execute the operation.

Do not declare additional SQL in XML for the same statement ID assuming one source will always override the other. Duplicate definitions can cause errors when building the configuration.

With SQL providers, the provider method name that supplies the SQL does not replace the Mapper method name in the statement ID rule. Business code calls the Mapper, not the statement by an arbitrary name taken from the provider.

## 11. Inheritance and Default Methods

### 11.1. Inherited Methods Have Their Own Resolution Path

```java
public interface BaseUserMapper {
    UserRow findById(@Param("id") Long id);
}

public interface UserMapper extends BaseUserMapper {
}
```

When obtaining a proxy for `UserMapper`, MyBatis can check for statements under the concrete Mapper namespace first and then inspect parent interfaces matching the inherited method according to its resolution mechanism.

Hence, the formula namespace plus method name is a good starting point for directly declared methods, but it should not become an assumption that all inheritance cases always use only the original declaring interface or only the child interface.

For an inherited Mapper hierarchy, establish clearly which namespace holds shared statements and where Mapper-specific statements reside. Testing via the actual child Mapper confirms real behavior.

Generics like `BaseMapper<T>` do not automatically let MyBatis know the table name for every type `T`. Generating CRUD automatically requires an additional mechanism; it is not an inherent capability of statement ID rules.

### 11.2. Not Every Method Needs a Statement

A `default` method with a Java body can perform convenience logic:

```java
default UserRow requireById(Long id) {
    UserRow user = findById(id);
    if (user == null) {
        throw new IllegalArgumentException("User not found");
    }
    return user;
}
```

This snippet resides in an interface that already has `findById`. MyBatis has a mechanism to invoke default method bodies; the `findById` call inside still requires its corresponding statement.

Do not add a SELECT named `requireById` just because that default method appears on the interface. Methods from `Object` should likewise not be treated as SQL operations requiring statements.

## 12. What Must Be Updated When Refactoring a Mapper?

### 12.1. Renaming a Method

Before:

```text
Java: findByStatus
XML:  <select id="findByStatus">
```

After renaming to `findActiveByStatus`, synchronize both:

```text
Java: findActiveByStatus
XML:  <select id="findActiveByStatus">
```

Any invocations using full statement ID strings, if present, must also be updated. Java refactoring tools do not always update configuration strings or XML depending on project setup.

### 12.2. Changing Package or Interface Name

Changing `example.persistence.UserMapper` to `example.account.AccountUserMapper` requires updating the corresponding namespace. Also check:

- XML path if relying on co-location conventions.
- Mapper declarations in configuration or Spring scan scope.
- Cross-namespace statement, resultMap, or fragment references.
- Tests or code directly using full statement IDs.

### 12.3. Renaming a Parameter

Changing `@Param("displayName")` to `@Param("name")` does not change the operation ID, but placeholders and dynamic SQL expressions referencing that name must be updated.

### 12.4. Changing Result Shape

If a statement keeps the same name while SQL changes returned columns, check resultMaps, DTOs, TypeHandlers, and return types. Name linking may stay intact while the data contract is broken.

Verification after refactoring includes both **identifiers** and **behavior**, not just whether Java compiles.

## 13. Checking Statements in Configuration

You can verify that an expected ID is present in the configuration:

```java
String statementId = "example.persistence.UserMapper.findById";

if (!factory.getConfiguration().hasStatement(statementId)) {
    throw new IllegalStateException("Missing statement: " + statementId);
}
```

The example assumes `factory` has already been built and Mapper resources have been loaded. Checking configuration lookup can also expose unresolved declarations during resolution.

You can check the command type as well when needed:

```java
import org.apache.ibatis.mapping.SqlCommandType;

SqlCommandType commandType = factory.getConfiguration()
    .getMappedStatement(statementId)
    .getSqlCommandType();

if (commandType != SqlCommandType.SELECT) {
    throw new IllegalStateException("Statement is not SELECT");
}
```

These checks confirm existence and command type; they do not prove that:

- Placeholders resolve to the right values.
- SQL is valid on the target database.
- ResultMap maps data accurately.
- Transactions commit/roll back per business rules.
- The query performs adequately.

Therefore, combine them with calling the Mapper in integration tests using predefined fixture data. Mocking the interface cannot prove XML was loaded or namespaces match.

### 13.1. Calling SqlSession Directly by String

Mapper interfaces are not the only way to invoke statements:

```java
UserRow user = session.selectOne(
    "example.persistence.UserMapper.findById",
    java.util.Collections.singletonMap("id", 10L)
);
```

This code uses the exact registered full ID. When using strings directly, always use the full name to avoid depending on a short name that may collide across namespaces.

Two different Mappers can both have a `findById` method because namespaces distinguish them. A shortened name containing only `findById` fails to express that contract and can become ambiguous.

## 14. Diagnosing Linking Errors in Order

| Symptom | What to Check First |
| --- | --- |
| Cannot obtain Mapper from registry | Is the interface registered in this factory? |
| `Invalid bound statement (not found)` | Full ID, namespace, method name, and loaded SQL resources |
| Duplicate statement definition error | Duplicate XML/annotation sources, duplicate resources, or overloads |
| `Parameter '...' not found` | `@Param` names and parameter/dynamic SQL expressions |
| Table or column not found | Database/schema and SQL content, after linking has succeeded |
| Result returned with wrong properties | ResultMap, column names, and TypeHandlers |
| Mapper works in one factory but not another | Mapper configuration and resources for each factory |

For example, if an error message points to:

```text
example.persistence.UserMapper.findByStatus
```

check in sequence:

1. Does the interface in use have the right package and name?
2. Does the XML have the exact namespace?
3. Is there a statement with `id="findByStatus"`?
4. Was that resource actually loaded into the current factory?
5. Was the method renamed without updating the XML?
6. If inheritance is involved, which namespace holds the statement?
7. If multiple DataSources/factories exist, is the Mapper attached to the right configuration?

There is no need to swap transaction managers or enable caching to fix a statement-not-found error. Those components play different roles in the data access pipeline.

## 15. Self-Check

1. Interface `com.acme.orders.OrderMapper` has method `findRecent`; what is the standard statement ID?
2. Does the XML filename directly substitute for the namespace?
3. Does changing `@Param("id")` to `@Param("orderId")` change the statement ID?
4. Why do two overloads `find(Long)` and `find(String)` not create two independent statements by signature?
5. Are Java methods needed for each `<resultMap>` and `<sql>` element?
6. If `hasStatement` returns true, can you conclude that SQL and mappings are both correct?
7. When moving a Mapper to a new package, is updating Java imports enough?

**Suggested Answers:**

1. `com.acme.orders.OrderMapper.findRecent`.
2. No. The namespace is inside the XML content; filename and path affect resource loading.
3. It does not change the ID, but placeholders and expressions using the parameter name must be synchronized.
4. The ID rule is based on namespace and method name, without automatically appending argument type lists.
5. No. They are supporting configuration elements, not executable statements matching regular SQL methods.
6. Not yet. Parameters, SQL, results, and transactions must be tested with appropriate real behavior.
7. Not yet. You must check the namespace, XML resource, Mapper registration/scanning, and related identifier references.

A maintainable link has matching interface, namespace, and statement IDs, along with a single clear SQL source per operation. When these names are managed as a contract, writing proactive SQL and mapping data with MyBatis becomes easier to read, refactor, and diagnose.