# Invalid bound statement Error and Namespace Binding

The `Invalid bound statement (not found)` error indicates that MyBatis cannot find an SQL declaration matching a Mapper method in the configuration currently in use. This is a binding error between the Java method and the mapped statement, not a message that the database rejected the SQL statement.

An interface that Spring has already created as a bean can still encounter this error on its first method call. Common causes include mismatched `namespace` or `id`, unloaded XML, a Mapper attached to the wrong `SqlSessionFactory`, or a statement excluded due to database-specific configuration.

This lesson explains how MyBatis names statements, how to inspect the actual runtime configuration, and a step-by-step workflow to locate the cause without guessing at SQL changes.

## 1. Understanding the binding key between Java and SQL

Consider the interface:

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    String findStatusById(@Param("id") long id);
}
```

For a method declared directly in the interface, the statement name MyBatis looks up has the form:

```text
Fully qualified name of Mapper interface + "." + method name
```

In this example:

```text
com.example.order.OrderMapper.findStatusById
```

Corresponding XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.order.OrderMapper">
  <select id="findStatusById" resultType="java.lang.String">
    SELECT status
    FROM orders
    WHERE id = #{id}
  </select>
</mapper>
```

When the XML is loaded, MyBatis combines:

```text
namespace = com.example.order.OrderMapper
id        = findStatusById
---------------------------------------------------------
statement = com.example.order.OrderMapper.findStatusById
```

Both parts must match the Java names exactly. MyBatis does not infer `namespace` from the application package, table name, file name, or Spring bean name.

### Easily confused names

| Component | Example | Role |
| --- | --- | --- |
| Mapper interface | `com.example.order.OrderMapper` | Java type called by the application |
| `namespace` | `com.example.order.OrderMapper` | Leading part of the statement name in XML |
| `select/@id` | `findStatusById` | Trailing part of the statement name |
| XML file name | `OrderMapper.xml` | Resource name for loading the XML |
| Spring bean name | Could be `orderMapper` | Bean name in the Spring container |
| `@Param` | `id` | Parameter name used by SQL |

Changing the bean name or `@Param` will not fix an incorrect `namespace`. Renaming the XML file does not automatically change the statement name inside the file.

## 2. Turning the error message into a specific lookup question

Example:

```text
org.apache.ibatis.binding.BindingException:
Invalid bound statement (not found):
com.example.order.OrderMapper.findStatusById
```

Take the exact string after `(not found):` as the investigation key. The question to answer is:

> Does the `Configuration` of the `SqlSessionFactory` used by this Mapper contain the statement `com.example.order.OrderMapper.findStatusById`?

Do not start by rewriting the SQL from `SELECT` to another form. If the statement has not been found yet, MyBatis cannot use that statement's SQL to build and execute a JDBC command.

The error may appear only when the method is called, because registering a Mapper proxy does not always verify at application startup that every method has a statement. Startup success alone is therefore not enough to confirm all Mappers are bound properly.

### Distinguishing from similar errors

| Symptom | Diagnostic focus |
| --- | --- |
| `Invalid bound statement (not found)` | Statement name and the configuration holding statements |
| `Parameter 'id' not found` | How parameters are named, passed, and accessed |
| `No qualifying bean ... OrderMapper` | Mapper bean registration or scanning in Spring |
| `Mapped Statements collection already contains key ...` | Duplicate statement declarations |
| Failed to parse Mapper XML | XML syntax, Java types, `resultMap` references, SQL fragments, or resources |
| SQL syntax error from database | SQL already reached JDBC preparation or execution |

All of these errors can appear in the same application initialization chain. Read the deepest cause rather than relying solely on the outer wrapper exception name.

## 3. Check `namespace` and `id` first

### 3.1. `namespace` must match the fully qualified interface name

Wrong:

```xml
<mapper namespace="OrderMapper">
```

Wrong when the actual package is `com.example.order`:

```xml
<mapper namespace="com.example.orders.OrderMapper">
```

Correct for the example:

```xml
<mapper namespace="com.example.order.OrderMapper">
```

`namespace` is not a type alias. Registering an alias for a model type does not allow shortening the Mapper interface name in `namespace` while keeping normal binding.

A common mistake after refactoring is when the IDE renames a package or interface without updating the `namespace` string in XML. Searching for the old fully qualified name helps uncover this mismatch.

### 3.2. `id` must match the method name

Interface declares:

```java
String findStatusById(@Param("id") long id);
```

But XML uses:

```xml
<select id="findStatus" resultType="java.lang.String">
  SELECT status FROM orders WHERE id = #{id}
</select>
```

The actual statement is `com.example.order.OrderMapper.findStatus`, while the Mapper looks for `com.example.order.OrderMapper.findStatusById`.

Having the right parameter name `id` does not compensate for the wrong statement name. The method name and `select/@id` must stay synchronized.

In XML Mappers, declare the local `id` within the namespace:

```xml
<select id="findStatusById" resultType="java.lang.String">
  SELECT status FROM orders WHERE id = #{id}
</select>
```

Do not put the entire fully qualified interface name into `select/@id`; `namespace` already handles that part. Statement elements in Mapper XML do not use a dotted `id` to declare the full name this way.

### 3.3. Watch case sensitivity and newly added methods

The following names are distinct:

```text
findStatusById
findStatusByID
findstatusById
```

A newly added method on an interface also needs a corresponding SQL declaration, such as XML or an appropriate annotation. MyBatis does not automatically generate queries from Java method names alone like some other repository mechanisms do.

## 4. Inspecting the actual statements in `Configuration`

Looking only at source code, you might be viewing the right XML while the application runs a different build or uses a different factory. Inspecting runtime configuration separates these two cases.

```java
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;

public final class MapperDiagnostics {
    private MapperDiagnostics() {
    }

    public static void verifyOrderMapper(SqlSessionFactory factory) {
        Configuration configuration = factory.getConfiguration();
        String expected =
            "com.example.order.OrderMapper.findStatusById";

        if (!configuration.hasStatement(expected)) {
            throw new IllegalStateException(
                "Missing mapped statement: " + expected
            );
        }
    }
}
```

This snippet checks statement registration without running an SQL query. However, certain MyBatis inspection operations may trigger completion of pending declarations. If an XML reference error appears during this step, read and fix that error first.

To inspect nearby names, you can list a namespace prefix:

```java
String prefix = "com.example.order.OrderMapper.";

factory.getConfiguration()
    .getMappedStatementNames()
    .stream()
    .filter(name -> name.startsWith(prefix))
    .sorted()
    .forEach(System.out::println);
```

Use the project logger if inspecting inside a real application. Log only the relevant statement names; there is no need to log full SQL, parameter values, or result data.

### Interpreting the results

| Observed result | Investigation direction |
| --- | --- |
| Has `findStatus` but missing `findStatusById` | Wrong `id` or renamed method |
| Has statements under `com.example.orders.OrderMapper` | Wrong package in namespace or stale XML being used |
| No statements under expected namespace | XML not loaded, wrong factory, or entire related configuration not picked up |
| Statement exists in factory A, but Mapper uses factory B | Wrong Mapper-to-session/factory wiring |
| Statement and factory match, yet old error persists | Verify log, instance, artifact, and timestamp belong to the same run |

Do not use short names like `findStatusById` to conclude Mapper binding is correct. MyBatis may retain short names for lookup in some situations, but the fully qualified name clearly verifies the intended namespace and avoids ambiguity across multiple Mappers.

## 5. Is the XML loaded or only present in source?

A file with the right namespace is not guaranteed to be read by MyBatis. Distinguish:

```text
File exists in repository
          |
File included in runtime classpath
          |
Loading mechanism selects the file
          |
XML parsed successfully
          |
Statement registered in active Configuration
```

If this chain breaks at any step before the end, the Mapper may fail to find the SQL.

### 5.1. Plain MyBatis

XML resources can be registered in `mybatis-config.xml`:

```xml
<mappers>
  <mapper resource="mappers/OrderMapper.xml"/>
</mappers>
```

The `resource` path is relative to the classpath. With the source structure:

```text
src/main/resources/mappers/OrderMapper.xml
```

the resource path is:

```text
mappers/OrderMapper.xml
```

Do not use `src/main/resources/...` as the classpath path in a packaged artifact.

Also confirm that the exact configuration file being edited is the one passed to `SqlSessionFactory` creation. Editing a different `mybatis-config.xml` than the one loaded by the application has no effect.

### 5.2. Spring Boot Starter

Example configuration loading XML from a dedicated directory:

```yaml
mybatis:
  mapper-locations: classpath*:/mappers/**/*.xml
```

And scanning interfaces:

```java
@MapperScan("com.example.order")
```

Two independent tasks must succeed:

1. Register the Mapper interface so a bean/proxy exists.
2. Load the SQL declarations into the factory used by that proxy.

`@MapperScan` does not mean every XML in every directory will be discovered. MyBatis can automatically locate an XML with the same name and package path alongside the interface in certain Mapper registration flows, but you should not generalize that mechanism to arbitrary XML directories.

If relying on co-located XML lookup beside the interface, a matching classpath location for the example interface is:

```text
com/example/order/OrderMapper.xml
```

The file can reside at `src/main/resources/com/example/order/OrderMapper.xml` in the source tree. It does not have to sit next to the `.java` file to end up at that classpath location.

### 5.3. Verifying resources in the final artifact

If it works in the IDE but fails in the JAR, inspect the actual JAR rather than just the source tree:

```powershell
jar tf '.\target\app.jar' |
    Select-String -SimpleMatch 'OrderMapper.xml'
```

Replace the example artifact name with the actual one. For Gradle, artifacts are usually under `build/libs`.

A standard JAR may contain:

```text
mappers/OrderMapper.xml
```

A Spring Boot executable JAR may contain:

```text
BOOT-INF/classes/mappers/OrderMapper.xml
```

Classpath configuration in the application still uses `mappers/OrderMapper.xml`, without adding the physical `BOOT-INF/classes` prefix.

If the XML belongs to a dependency placed under `BOOT-INF/lib`, inspect the corresponding dependency JAR as well. Listing entries of the outer JAR does not recursively list contents of nested JARs.

If the XML is not packaged, fix the resource source or packaging process first. A broader search pattern cannot find a resource that does not exist on the runtime classpath.

## 6. Identifying the right `SqlSessionFactory`

Each `SqlSessionFactory` has its own `Configuration`. Statements registered in one factory do not automatically appear in another factory.

Common scenario in multi-datasource applications:

```text
OrderMapper ---------> reportingSqlSessionFactory
                              |
                              +-- contains only Reporting statements

ordersSqlSessionFactory
        |
        +-- contains com.example.order.OrderMapper.findStatusById
```

The XML is loaded and the statement name is right, yet the Mapper looks in a different configuration and still fails.

In MyBatis Spring, specify the factory when scanning the corresponding Mapper group:

```java
@MapperScan(
    basePackages = "com.example.order",
    sqlSessionFactoryRef = "ordersSqlSessionFactory"
)
```

`ordersSqlSessionFactory` must be the factory bean actually configured to load this group's XML. If using `sqlSessionTemplateRef`, check which factory that template links to.

When verifying with `hasStatement`, inject the exact factory by name rather than grabbing any bean matching the type. For example:

```java
@Autowired
@Qualifier("ordersSqlSessionFactory")
private SqlSessionFactory ordersFactory;
```

If the application constructs `SqlSessionFactoryBean` manually, confirm whether configuration code calls `setMapperLocations(...)` or uses the expected XML loading mechanism. Do not assume `mybatis.mapper-locations` automatically applies to every manually created factory.

Spring profiles and external configuration can also alter the effective factory, datasource, or XML pattern. Investigate the values active at runtime, not just defaults in source.

## 7. Checking SQL annotations and special interface cases

### 7.1. Annotation-based Mappers need valid SQL annotations

Example without XML for this method:

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface OrderMapper {
    @Select("SELECT status FROM orders WHERE id = #{id}")
    String findStatusById(@Param("id") long id);
}
```

The annotation must belong to MyBatis and the Mapper must be registered in the active configuration. `@Mapper` or `@MapperScan` handles interface registration; they do not generate SQL for methods on their own.

With `@SelectProvider`, `@InsertProvider`, and corresponding providers, check the SQL annotation and provider configuration on the method. A provider execution error typically produces a different message from a missing mapped statement, so preserve the cause chain while diagnosing.

Choose one place to declare SQL for a given statement. Adding `@Select` as a temporary workaround while XML with the same `namespace.id` is still loaded can cause duplicate declarations or obscure the SQL source.

### 7.2. Do not use overloading to route statements by parameter type

Example to avoid when wanting two different SQL statements:

```java
Order findByKey(long id);
Order findByKey(String businessCode);
```

Ordinary statement names are based on the method name, not the parameter type signature. Two overloads do not automatically create two separate XML keys for MyBatis to pick by argument type.

Use distinct names instead:

```java
Order findById(long id);
Order findByBusinessCode(String businessCode);
```

Then declare the matching `id`s. This also makes error messages clearly identify which method is missing SQL.

### 7.3. Mapper inheritance requires checking where the method is declared

For a method inherited from a parent interface, MyBatis resolves statements along the interface hierarchy; resolution is not simply taking the child interface name and stopping.

When an error occurs in an inheritance hierarchy:

- Identify which interface declares the Java method.
- Identify which namespace currently holds the statement.
- Check which fully qualified name actually exists in `Configuration`.
- Avoid duplicating multiple SQL copies just to try bypassing the error.

Do not assume a `BaseMapper<T>` automatically has full CRUD just because the interface declares generic methods. Core MyBatis still requires a source providing appropriate statements. If the project uses an extension library to generate statements, inspect that library's mechanism and factory; do not extrapolate extension library behavior into default MyBatis behavior.

`default` methods that merely coordinate other Java calls do not necessarily need a separate XML statement. If an error occurs inside that call chain, identify which underlying Mapper method is actually requesting SQL.

## 8. Statement excluded by `databaseId`

A Mapper XML may be present in the JAR and parsed, yet a specific statement is skipped because `databaseId` does not match.

Example:

```xml
<mapper namespace="com.example.order.OrderMapper">
  <select id="findStatusById"
          databaseId="postgresql"
          resultType="java.lang.String">
    SELECT status FROM orders WHERE id = #{id}
  </select>
</mapper>
```

If `Configuration.databaseId` is not `postgresql`, the statement specific to that value is not selected. Without a suitable generic declaration, the method still lacks a statement.

Check the runtime value:

```java
String databaseId = factory.getConfiguration().getDatabaseId();
```

What must be compared is the `databaseId` MyBatis actually uses, not a guessed driver name or profile name. When using `DatabaseIdProvider`, the value may be mapped from the database product name to an application-defined short name.

If database-specific SQL is unnecessary, omit `databaseId`. If multiple database engines must be supported, configure variants and generic fallback declarations intentionally. When both a matching variant and a generic declaration share the same name, MyBatis follows its rules to select the matching variant; do not copy multiple statements with the same `id` arbitrarily to work around errors.

Errors often arise when test and production environments use different databases, or one factory has not been wired with `DatabaseIdProvider` like the other.

## 9. Step-by-step diagnostic workflow

### Step 1: Preserve the statement key from the error

Record the full name, Mapper method invoked, active profile, and running artifact. Correlate logs from the same application instance to avoid mixing logs across deployments.

### Step 2: Compare Java and XML names

Compare package, interface name, method name, `namespace`, and `id`. For inherited methods, also inspect parent interfaces and where the SQL is declared.

### Step 3: Verify the factory bound to the Mapper

In a single-factory application, verify how that factory is initialized. In a multi-factory application, trace from the Mapper to the corresponding `SqlSessionTemplate` and `SqlSessionFactory`.

### Step 4: Query `Configuration` directly

Check `hasStatement` with the fully qualified name. List nearby names in the relevant namespace when needed.

### Step 5: If missing, inspect the loading source

For XML, check runtime resources, patterns, and XML parsing errors. For annotations, check SQL annotations and Mapper registration. If the entire namespace has no statements, prioritize investigating the loading step or factory.

### Step 6: Check statement selection conditions

If other statements in the same XML appear while only one is missing, inspect `id`, `databaseId`, and incomplete declarations caused by related reference errors.

### Step 7: Verify the fix with a fresh artifact

Rebuild via the project's build process, inspect the final artifact, and run the failing flow in a test environment. A successful run in the IDE does not verify that the deployed JAR carries the new XML.

## 10. Testing bindings without depending on business data

An integration test can verify that critical methods have statements registered:

```java
import java.util.List;

import org.apache.ibatis.session.SqlSessionFactory;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class OrderMapperBindingTest {
    @Autowired
    private SqlSessionFactory sqlSessionFactory;

    @Test
    void registersRequiredStatements() {
        List<String> required = List.of(
            "com.example.order.OrderMapper.findStatusById"
        );

        for (String statement : required) {
            assertTrue(
                sqlSessionFactory.getConfiguration()
                    .hasStatement(statement),
                "Missing mapped statement: " + statement
            );
        }
    }
}
```

This example uses JUnit 5, Java with `List.of`, and a single factory. The test environment needs enough configuration to start the application context, including a datasource if factory creation requires it. With multiple factories, add the appropriate bean qualifier at the injection point.

This test catches wrong names or unloaded statements without knowing how many orders exist in the database. It does not verify SQL syntax, column names, result mapping, transaction effectiveness, or TypeHandler behavior.

Because the test classpath can differ from the runtime classpath, add artifact verification whenever resource layout or packaging changes. For `databaseId`-dependent SQL, run tests under configurations representative of supported database engines.

There is no need to hard-code every method of every Mapper just for a ceremonial test. Prioritize bindings that previously broke, multi-factory boundaries, and critical business flows; combine with real query integration tests when SQL verification is needed.

## 11. Three typical scenarios

### Scenario A: package renamed while XML kept the old namespace

**Observation:** error asks for `com.example.order.OrderMapper.findStatusById`, while the statement list contains `com.legacy.order.OrderMapper.findStatusById`.

**Cause:** XML was loaded, but the registration key does not match the new interface.

**Fix:** update `namespace`, review related XML references using fully qualified names, and build a new artifact. Do not just rename the XML file.

**Verification:** the statement under the new name exists in the right factory and the Mapper method executes.

### Scenario B: XML is valid but the Mapper uses the wrong factory

**Observation:** `ordersFactory.hasStatement(...)` returns true, but the Mapper was scanned into the group using the reporting factory.

**Cause:** the SQL resides in a different `Configuration` than the one the proxy queries.

**Fix:** adjust the Mapper scan package scope and factory/template reference for the order group.

**Verification:** re-verify the exact factory bean linked to the Mapper, then execute a test read flow. Do not copy XML to both datasources to mask miswired bindings.

### Scenario C: only production is missing one method

**Observation:** other statements in the same XML work, but the method with `databaseId="postgresql"` is missing; the runtime `databaseId` turns out to be `PostgreSQL` or `null`.

**Cause:** the variant selection condition does not match the effective configuration.

**Fix:** align the provider configuration and the statement's `databaseId` value, or use a generic declaration if the SQL does not need to differ by database.

**Verification:** a production-equivalent factory has the expected statement; test the SQL against the target database engine.

## 12. Changes that do not fix the root cause

- Adding `@Param` when the statement does not exist yet: this annotation handles parameter names, not SQL registration.
- Simply adding `@Mapper` when the bean already exists: having a proxy does not guarantee SQL was loaded.
- Changing `resultType` or `resultMap` to fix a wrong `namespace.id`: result mapping happens after statement lookup.
- Copying XML into multiple arbitrary directories: easily leaves stale versions or creates duplicate declarations without knowing which directory the factory reads.
- Enabling SQL logging and waiting to see the failing method's SQL: if the statement cannot be found, that SQL never reaches execution.
- Restarting only one instance when multiple instances are serving: requests may still hit an older artifact version.

A verifiable fix always answers three questions: which statement name is the Java method requesting, where is that name registered, and does the Mapper actually use the `Configuration` containing it?