# Detecting Unregistered Mappers or Missing Statements

## 1. Two Errors That Look Alike on the Surface but Break at Different Points

An application can have both a Mapper interface and an XML file in its source tree yet still fail to execute SQL. What must be verified is whether those components were loaded into **the configuration of the factory actually serving the call**.

In the **Mapper** chapter of the **MYBATIS** module, two distinct errors must be separated:

- **Unregistered Mapper:** MyBatis does not yet know the interface in that configuration's `MapperRegistry` to create a proxy.
- **Missing Statement:** the interface may already be registered, yet the invoked method cannot locate its corresponding statement.

MyBatis lets Java applications write SQL proactively and map parameters and results consistently. For a Java call to reach an SQL query, the interface, namespace, method name, statement ID, and factory must all align.

Do not handle both errors by randomly adding annotations or changing paths across multiple places simultaneously. Valuable diagnostics start from the first missing link in the chain.

## 2. Path from Interface to Statement

```mermaid
flowchart TD
    A[Application uses a specific SqlSessionFactory] --> B[Factory Configuration]
    B --> C{Is interface in MapperRegistry?}
    C -->|No| D[Error: Mapper not registered]
    C -->|Yes| E[Create or retrieve Mapper proxy]
    E --> F[Call query or update method]
    F --> G{Found matching MappedStatement?}
    G -->|No| H[Error: statement does not exist]
    G -->|Yes| I[Build SQL and parameters]
    I --> J[JDBC execution and result mapping]
```

For a method declared directly on the interface:

```java
package com.example.persistence;

public interface CustomerMapper {
    String findNameById(long id);
}
```

The statement ID is normally formed from:

```text
namespace + "." + method name
```

In this example:

```text
com.example.persistence.CustomerMapper.findNameById
```

The XML filename does not decide the namespace. A file named `CustomerMapper.xml` declaring a different namespace still fails to create the link that the method expects.

For inherited methods, MyBatis uses lookup logic involving declaring and parent interfaces; do not apply simple string concatenation blindly to every reflected method while ignoring inheritance structure. The diagnostic examples below focus on directly declared methods so the path is straightforward to verify.

## 3. Recognizing Error Messages

| Typical Message or Symptom | What to Check First |
| --- | --- |
| `Type interface ... is not known to the MapperRegistry` | Is the interface registered in the right Configuration? |
| `Invalid bound statement (not found): ...` | Statement ID, XML/annotations, and the factory backing the proxy |
| Mapper bean not found in Spring | Bean scanning/registration and Spring integration configuration |
| Mapper XML resource not found | Runtime classpath and resource path |
| `Mapped Statements collection already contains key ...` | Duplicate statement ID declaration |
| Referenced resultMap or SQL fragment not found | Dependent definition unloaded or misnamed |
| Parameter such as `id` not found | Statement was likely found; inspect parameter binding |
| Table or column does not exist | SQL reached the database layer; inspect schema and SQL |

Full messages may be wrapped inside Spring or application-layer exceptions. Read down the cause chain to the underlying MyBatis error rather than looking only at the outermost exception type.

"No Mapper bean" and "MapperRegistry does not know the interface" are also two separate layers. Either Spring did not create an injectable bean, or a MyBatis configuration exists without that interface added to it.

## 4. Inspecting the Exact Active Configuration

In plain MyBatis, obtain the configuration from the factory that your code is about to open a session from:

```java
Configuration configuration = factory.getConfiguration();

boolean mapperRegistered =
    configuration.hasMapper(CustomerMapper.class);

System.out.println("Mapper registered: " + mapperRegistered);
```

If this is `false`, there is no need to invoke JDBC to explain why creating a Mapper proxy failed. Inspect the interface registration path.

If this is `true`, check the specific statement:

```java
String statementId =
    "com.example.persistence.CustomerMapper.findNameById";

boolean statementRegistered =
    configuration.hasStatement(statementId);

System.out.println("Statement registered: " + statementRegistered);
```

In its default form, `hasStatement` may trigger MyBatis to resolve pending definitions. If a referenced resultMap or SQL fragment is invalid, this call can raise a configuration error rather than returning `false`. That underlying cause is valuable diagnostic information to preserve.

There is an overload to observe without triggering completion of pending statements:

```java
boolean alreadyPresent =
    configuration.hasStatement(statementId, false);
```

Here `false` controls the validation/completion step, not "ignore namespace." If it returns `false` while configuration is not yet fully resolved, do not conclude the XML file definitely does not exist.

### Limits of Metadata Inspection

Both Mapper and statement existing only proves metadata links loaded. It does not prove:

- Parameter values match SQL expectations.
- Tables, columns, and permissions are valid.
- ResultMap builds the right objects.
- The data source points to the intended database.

After metadata checks, an integration call against known fixture data is still required to prove the live execution path.

## 5. Ways to Register Mappers in Plain MyBatis

### 5.1. Registering via XML Resource

```xml
<mappers>
  <mapper resource="mapper/CustomerMapper.xml"/>
</mappers>
```

MyBatis reads the XML resource, loads statements, and can link the namespace to the matching interface if that interface exists on the classpath.

The `resource` path is relative to the runtime classpath root, not relative to the directory holding the config file. Do not include `src/main/resources` in the resource string of a normally packaged application.

### 5.2. Registering by Mapper Class

```xml
<mappers>
  <mapper class="com.example.persistence.CustomerMapper"/>
</mappers>
```

Or in Java:

```java
configuration.addMapper(CustomerMapper.class);
```

This registers the interface and reads its SQL annotations. MyBatis also has a mechanism to check for XML at the logical co-located path matching the interface, such as:

```text
com/example/persistence/CustomerMapper.xml
```

That does not mean it searches for every file named `CustomerMapper.xml` across any arbitrary folder on the classpath. If XML resides in `mapper/CustomerMapper.xml`, ensure it is loaded via an explicit appropriate path.

### 5.3. Registering by Package

```xml
<mappers>
  <package name="com.example.persistence"/>
</mappers>
```

Scanning to register interfaces still requires methods to have a valid SQL source: annotations, loaded XML, or corresponding SQL providers.

Do not equate "interface was scanned" with "every method has a statement." A proxy can be created before a method lacking SQL is ever invoked.

### 5.4. @Mapper Does Not Start Scanning in Plain Applications

`org.apache.ibatis.annotations.Mapper` is typically recognized by integration scanners. Simply placing this annotation on an interface does not make a plain MyBatis program discover interfaces automatically without explicit registration or scanning setup.

Similarly, naming a package with the word `mapper` does not automatically register that package.

## 6. Minimal Example with Complete Linkage

### 6.1. Source and Resource Structure

```text
src/main/java/
  com/example/MapperDiagnostics.java
  com/example/persistence/CustomerMapper.java
src/main/resources/
  mybatis-config.xml
  mapper/CustomerMapper.xml
```

The example uses MyBatis with a project-managed H2 JDBC driver version. The factory reads XML from the classpath; schema is prepared before executing the illustrative query.

### 6.2. Interface

```java
package com.example.persistence;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    String findNameById(@Param("id") long id);
}
```

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.CustomerMapper">
  <select id="findNameById" resultType="java.lang.String">
    SELECT display_name
    FROM customer
    WHERE id = #{id}
  </select>
</mapper>
```

Three names to verify directly:

| Location | Value |
| --- | --- |
| Interface | `com.example.persistence.CustomerMapper` |
| XML namespace | `com.example.persistence.CustomerMapper` |
| Method name and select ID | `findNameById` |

### 6.4. MyBatis Configuration

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <environments default="verification">
    <environment id="verification">
      <transactionManager type="JDBC"/>
      <dataSource type="UNPOOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:mapper_diagnostics;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/CustomerMapper.xml"/>
  </mappers>
</configuration>
```

Local H2 settings are solely for illustration. Do not replace your application's real data source configuration with this snippet to troubleshoot a Mapper linking issue.

### 6.5. Bootstrap Verification and Live Call Code

```java
package com.example;

import java.io.InputStream;
import java.sql.Connection;
import java.sql.Statement;
import com.example.persistence.CustomerMapper;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MapperDiagnostics {
    private MapperDiagnostics() {
    }

    public static void main(String[] args) throws Exception {
        SqlSessionFactory factory;
        try (InputStream input =
                Resources.getResourceAsStream("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(input);
        }

        verifyRegistration(factory);
        initializeFixture(factory);

        try (SqlSession session = factory.openSession()) {
            String name = session.getMapper(CustomerMapper.class)
                .findNameById(101L);

            if (!"Lan Nguyễn".equals(name)) {
                throw new IllegalStateException("Incorrect Mapper call result");
            }
        }

        System.out.println("PASS: Mapper, statement, and minimal query flow");
    }

    private static void verifyRegistration(SqlSessionFactory factory) {
        Configuration configuration = factory.getConfiguration();
        if (!configuration.hasMapper(CustomerMapper.class)) {
            throw new IllegalStateException("CustomerMapper is not registered");
        }

        String statementId =
            CustomerMapper.class.getName() + ".findNameById";
        if (!configuration.hasStatement(statementId)) {
            throw new IllegalStateException("Missing statement: " + statementId);
        }
    }

    private static void initializeFixture(SqlSessionFactory factory)
            throws Exception {
        try (Connection connection = factory.getConfiguration()
                .getEnvironment().getDataSource().getConnection()) {
            connection.setAutoCommit(true);
            try (Statement statement = connection.createStatement()) {
                statement.execute("CREATE TABLE customer ("
                    + "id BIGINT PRIMARY KEY, "
                    + "display_name VARCHAR(100) NOT NULL)");
                statement.executeUpdate("INSERT INTO customer "
                    + "(id, display_name) VALUES (101, 'Lan Nguyễn')");
            }
        }
    }
}
```

The program initializes fixture data once in a fresh test database. Never run this table creation step against an existing business database. Fixture SQL consists of illustrative constants, while the queried ID is bound through the Mapper parameter.

Two verification steps are clearly separated:

- `verifyRegistration` proves required metadata exists.
- The Mapper call proves minimal SQL, JDBC, and result mapping work with the fixture.

Missing registration is caught before serving business data, instead of waiting for the first live request to stumble onto that method.

## 7. Cause Group: Mapper Is Not Registered

### 7.1. Missing mappers Declaration or Missing addMapper

A plain application builds a factory from a Configuration without the interface. Even though the Java class compiled, `session.getMapper` cannot construct a proxy from that factory's registry.

The fix is choosing a registration path matching how SQL is organized. Do not just tweak imports on the interface or write a manual implementation class.

### 7.2. Scanned Package Does Not Contain the Actual Interface

For example, configuration scans `com.example.mapper` while the interface sits in `com.example.persistence`. Fix the base package to match the application's real layout.

Do not use filesystem path notation as a package name. Java packages use dots; classpath resource paths use `/`.

### 7.3. Factory A Registered It, but the Session Comes from Factory B

Applications with multiple data sources can build multiple factories. An interface registered in factory A's registry does not automatically appear in factory B.

Inspect the factory that the service/DAO actually uses, not just a familiar-looking configuration bean. A test that builds factory A successfully does not prove live traffic runs through A.

### 7.4. Interfaces Sharing a Short Name in Different Packages

Two interfaces sharing the simple name `CustomerMapper` with different fully qualified names are distinct types. Verify caller imports and the full XML namespace.

In complex classloader environments, two classes with the same fully qualified name loaded by separate classloaders can also have distinct type identities. Consider this possibility only after ruling out common package, factory, and packaging mistakes.

## 8. Cause Group: Interface Exists, Statement Is Missing

### 8.1. Wrong Namespace

Incorrect example:

```xml
<mapper namespace="com.example.mapper.CustomerMapper">
  <select id="findNameById" resultType="java.lang.String">
    SELECT display_name FROM customer WHERE id = #{id}
  </select>
</mapper>
```

While the interface belongs to `com.example.persistence.CustomerMapper`, the statement above is registered in a different namespace. Fix the namespace to match the target interface and verify the resource is loaded.

### 8.2. Wrong Statement ID or Case Mismatch

Method `findNameById` will not match a statement with `id="findNameByID"` or `id="getNameById"`.

In Mapper XML bound to an interface, keep the local ID equal to the method name, while the namespace holds the interface's fully qualified name. Do not repeat the interface name inside the ID just to "be extra thorough."

### 8.3. XML Exists on Disk, Missing from Runtime Classpath

A file in the source tree does not prove it was packaged. Check artifact resources and the runtime environment:

- Was the XML placed inside a resources directory?
- Was it excluded by packaging configuration?
- Is the resource path rooted correctly at the classpath root?
- Was the file mistakenly placed only inside test resources?
- Does the running artifact contain the latest version of the XML?

If the main config file moves into a subdirectory, do not assume Mapper resource paths become relative to that subdirectory.

### 8.4. Interface Registered, XML Outside Auto-Discovery Path

Registering a Mapper class searches for XML at the logical path co-located with the interface. It will not automatically scan an arbitrary `mapper/` directory unless configured to load those resources.

Fix by aligning the layout or loading XML explicitly. Do not duplicate the same XML across multiple paths without understanding loading mechanics; doing so causes conflicts or runs stale SQL versions.

### 8.5. Method Lacks SQL Annotations When Not Using XML

An interface registered via Java whose method has neither XML nor SQL annotations/providers lacks a standard statement to execute.

Example using an annotation instead of XML:

```java
@Select("SELECT display_name FROM customer WHERE id = #{id}")
String findNameById(@Param("id") long id);
```

`@Select` belongs to `org.apache.ibatis.annotations.Select`. When choosing this style, do not simultaneously declare a duplicate statement with the same ID in an XML file "just in case."

### 8.6. Overloads Do Not Generate Signature-Based Statement IDs

Two methods:

```java
Customer find(String email);
Customer find(long id);
```

do not automatically generate two SQL IDs from parameter types. Standard statement linking relies on method name within the namespace, so such overloading leads to conflicts.

Use distinct names reflecting query semantics, such as `findByEmail` and `findById`, and declare corresponding statements.

## 9. Advanced Cases Requiring Root-Cause Inspection

### 9.1. databaseId Excludes a Variant

If a statement only defines a variant for a specific `databaseId`, the active configuration might not match it. For example, the statement specifies `databaseId="postgresql"` while Configuration has no matching databaseId.

Check the active value:

```java
System.out.println(factory.getConfiguration().getDatabaseId());
```

Then verify the provider, mapped database IDs, and statement variants. Do not blindly delete `databaseId` attributes when SQL actually uses vendor-specific syntax.

### 9.2. Statement Depends on an Invalid Unresolved Definition

A `<select>` referencing `resultMap="customerResult"` where the resultMap is missing or in the wrong namespace may remain incomplete. The same applies to SQL fragments via `<include>` or cache references.

Fix the dependent definition. Adding the same `<select>` elsewhere does not make the broken resultMap valid and may add a duplicate-statement error.

### 9.3. Duplicate Identifier Is Not Missing Identifier

If MyBatis reports a statement ID already exists, look for duplicate registration sources or resources loaded via multiple paths. This is distinct from a missing statement.

Some MyBatis mechanisms track already-loaded resources to avoid re-reading the same source. Hence, seeing two config entries mention the same XML does not always trigger the identical error; inspect actual loaded resources and the reported duplicate key.

### 9.4. Short IDs Are Ambiguous

With direct `SqlSession` APIs, multiple namespaces can share a short ID like `findById`. Using the full ID removes ambiguity:

```java
session.selectOne(
    "com.example.persistence.CustomerMapper.findNameById",
    101L
);
```

This direct call is not a workaround for a misbound Mapper. It simply illustrates how statements are identified by namespace and ID; keep proper Mapper contracts in application code.

## 10. Diagnostics in Spring and Spring Boot

### 10.1. Bean Scanning and XML Loading Are Two Related Steps

An interface-scanning configuration may look like:

```java
import org.mybatis.spring.annotation.MapperScan;

@MapperScan("com.example.persistence")
public class PersistenceConfiguration {
}
```

This snippet assumes Spring loads the configuration class into the right application context. `@MapperScan` from MyBatis–Spring differs from merely adding standard `@ComponentScan`.

Under appropriate default scanning, `MapperScan` can register interfaces without requiring `@Mapper` on each one. If the project configures an annotation filter or marker interface, inspect those exact filter rules.

With the Spring Boot starter, `@Mapper` may be picked up by auto-configuration according to starter conditions. Do not assume every Spring setup scans identically without checking configuration.

### 10.2. XML Resources Must Be Loaded by the Integration Factory

Example properties configuration in an app using the corresponding starter:

```properties
mybatis.mapper-locations=classpath*:mapper/**/*.xml
```

This is Spring integration resource syntax, not a wildcard string you can pass verbatim into core MyBatis's `<mapper resource="..."/>`.

If a project manually declares `SqlSessionFactoryBean`, verify that bean receives the right `mapperLocations`. Do not assume an auto-configuration property automatically configures manually defined factories.

### 10.3. Multiple Factories Require Explicit Binding

For example, when a project defines dedicated factory beans:

```java
@MapperScan(
    basePackages = "com.example.orders.persistence",
    sqlSessionFactoryRef = "ordersSqlSessionFactory"
)
public class OrdersPersistenceConfiguration {
}
```

`ordersSqlSessionFactory` must match a real bean name. Verify the Mapper group, its XML files, and its corresponding transaction manager and data source.

When an interface is registered on one factory while the Spring Mapper proxy points to another factory, errors can look like missing XML even though the resource was loaded elsewhere.

### 10.4. Do Not Spin Up a New Factory to Bypass Errors in the Active Factory

Creating a plain MyBatis factory inside a Spring service might make one test run, yet it does not fix the injected Mapper configuration. It can also detach calls from expected Spring transactions.

Inspect and fix the exact bean/factory serving the business flow, then verify through the Mapper that the service actually receives.

## 11. Observing Resources and Registry Entries Safely

To check the example's classpath resource:

```java
System.out.println(
    Resources.getResourceURL("mapper/CustomerMapper.xml")
);
```

The URL shows where the resource was found by the corresponding loader. Finding a URL does not prove the active factory actually read that resource.

To inspect registered Mappers:

```java
for (Class<?> mapperType : factory.getConfiguration()
        .getMapperRegistry().getMappers()) {
    System.out.println(mapperType.getName());
}
```

For statements, prefer checking the specific failing full ID. When listing statement names for diagnostics, note that MyBatis may store both full and short lookup names, so entry count does not necessarily equal business SQL count.

Do not dump full connection credentials or user parameters when troubleshooting registration errors. Factory name, interface name, statement ID, and resource location are usually sufficient.

## 12. Startup Checks and Fail-Fast Limitations

An explicit check for critical statements can surface missing links before the app serves traffic. For example, verify full IDs for key business methods right after factory construction.

Do not write a blind loop over every Java method requiring every method to have a matching SQL statement of the same name. Distinguish:

- Abstract methods representing queries/updates.
- `default` methods with Java bodies.
- Inherited methods and their statement resolution rules.
- Special control methods, such as flush methods.
- Methods outside Mapper SQL mapping contracts.

Metadata checks also do not replace integration testing. A statement can exist while having invalid SQL syntax, schema mismatches, or broken result mapping.

A stronger process checks registration for required IDs, then executes small fixture-backed calls with explicit assertions in the test environment.

## 13. Practical Incident Triage Sequence

1. **Preserve the full error:** capture the interface/statement ID from the message and read nested causes.
2. **Identify the factory:** locate the factory or template actually used by the call path.
3. **Check hasMapper:** if absent, fix registration/scanning and associated factory binding.
4. **Check statement:** if Mapper exists yet statement is missing, verify namespace, method name, and SQL source.
5. **Check runtime resources:** confirm XML exists in the artifact and was loaded by the factory from the right path.
6. **Check special cases:** `databaseId`, unresolved definitions, inheritance, or overloads.
7. **Run a live call with known data:** verify SQL, parameters, and results once links are intact.

Each edit should test one specific hypothesis, such as "XML sits in `mapper/` while only class registration was used, so co-located lookup missed it." After fixing, re-verify that exact point and the real call.

Do not declare victory just because an old error disappeared if the program started returning null from the wrong data source.

## 14. Reinforcement Exercises

### Exercise 1: Classify the Error

`getMapper(CustomerMapper.class)` reports the interface is unknown to `MapperRegistry`. Should you immediately start editing `resultMap`?

**Hint:** no. The break is at interface registration in the active factory; `resultMap` only matters once the mapping source is loaded.

### Exercise 2: Read Name Linkage

The interface is in `com.example.persistence.CustomerMapper`, method is `findNameById`, and XML namespace is `com.example.mapper.CustomerMapper`. What identifier does the method directly expect, and where is the mismatch?

**Hint:** expects `com.example.persistence.CustomerMapper.findNameById`; the XML namespace uses the wrong package.

### Exercise 3: Explain Why Registration Alone Is Not Enough

`hasMapper` returns true, yet invoking a method throws invalid bound statement. State three possible causes.

**Hint:** XML not loaded, statement ID misspelled, or method lacks XML/annotation SQL. Also check factory identity and conditional definitions like `databaseId`.

### Exercise 4: Distinguish File Found vs. Loaded

`Resources.getResourceURL` finds the Mapper XML, yet Configuration still lacks the statement. Do these observations contradict each other?

**Hint:** no. A resource visible on the classpath does not mean the factory read it or that its contents produce the expected ID.

### Exercise 5: Multiple Factories

A test against factory A succeeds, yet a service using a Mapper bound to factory B fails. What should be fixed before copying XML everywhere?

**Hint:** identify the Mapper group, data source, and registration path of factory B; scan packages and mapper locations must point to the intended owner.

### Exercise 6: Distinguish Missing Statement from Wrong Parameter

An error states parameter `customerId` was not found and lists available names. Can you conclude the statement is unregistered?

**Hint:** no. Execution already reached parameter binding; compare `@Param`, input object properties, and SQL expressions.

## 15. Key Principles to Keep

Mapper registration and statement registration are two separate conditions. Verify both against the exact Configuration of the factory serving the call, then inspect interface FQCN, namespace, and method name.

Files in the source tree, resources visible at runtime, and resources loaded by the factory are three distinct states. In Spring, bean scanning and XML loading must both target the right factory.

Once metadata is complete, verify with a live call against known data. This builds a clean foundation for subsequent topics on parameters, resultMaps, dynamic SQL, TypeHandlers, transactions, and query optimization.