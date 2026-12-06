# Registering Mappers via resource, URL, class, or package

## Lesson Objectives

An interface named `CustomerMapper` does not automatically become a MyBatis Mapper. A `CustomerMapper.xml` file on disk is not automatically loaded either unless configuration specifies how to find it. Mapper registration is the step that puts the interface and required SQL statements into the configuration used by `SqlSessionFactory`.

This lesson belongs to the **Configuration** chapter of the **MYBATIS** module. The goal is to connect Mappers properly with developer-written SQL, laying the groundwork for parameter binding and result mapping before studying `resultMap`, dynamic SQL, `TypeHandler`, transactions, cache, batching, and Spring Boot integration in depth.

After this lesson, you will be able to:

- Distinguish registering a Mapper interface from loading Mapper XML.
- Use the four forms `resource`, `url`, `class`, and `package` in MyBatis core configuration.
- Explain the XML lookup convention when registering by interface.
- Verify relationships among resource path, namespace, statement ID, and Java method.
- Diagnose unregistered interfaces, missing statements, duplicate statements, and missing resources after packaging.

## 1. Two Components That Must Be Connected

Consider the interface:

```java
package example.mapper;

import example.domain.Customer;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);
}
```

And the Mapper XML:

```xml
<mapper namespace="example.mapper.CustomerMapper">
    <select id="findById" resultType="example.domain.Customer">
        SELECT id, email
        FROM customers
        WHERE id = #{id}
    </select>
</mapper>
```

When calling:

```java
CustomerMapper mapper = session.getMapper(CustomerMapper.class);
Customer customer = mapper.findById(42L);
```

MyBatis needs both facts in place:

1. Interface `example.mapper.CustomerMapper` is registered so a Mapper proxy can be created.
2. Statement `example.mapper.CustomerMapper.findById` is loaded so the method has corresponding SQL.

These are two related but non-identical states. An interface can be registered while a method still lacks a statement. Conversely, a Mapper XML with an arbitrary namespace can provide statements for string-based session calls without being attached to any interface.

```mermaid
flowchart TD
    A[Register interface] --> B[MapperRegistry]
    C[Load Mapper XML or read annotations] --> D[MappedStatements]
    B --> E[getMapper creates proxy]
    E --> F[Invoke Java method]
    D --> F
    F --> G[Look up statement by namespace and method]
    G --> H[Bind parameters, execute SQL, map results]
```

In common registration approaches, MyBatis links both sides. Still, developers must get names, paths, and resource structures right.

## 2. Four Forms Inside the mappers Element

MyBatis core configuration supports these forms:

```xml
<mappers>
    <mapper resource="mappers/CustomerMapper.xml"/>
    <mapper url="file:/opt/myapp/mappers/AuditMapper.xml"/>
    <mapper class="example.mapper.HealthMapper"/>
    <package name="example.reporting.mapper"/>
</mappers>
```

This illustrates syntax across different Mappers, not a recommendation to register the same Mapper through all four paths.

| Form | What Does the Input Point To? | Initial Action |
|---|---|---|
| `resource` | Mapper XML on the classpath | Reads and parses the XML file |
| `url` | Mapper XML via a URL | Opens the URL and parses the XML |
| `class` | Fully qualified name of a Mapper interface | Registers interface, reads annotations, and looks up XML by convention |
| `package` | Package containing Mapper interfaces | Scans and registers discovered interfaces |

Each `<mapper>` element picks exactly one of `resource`, `url`, or `class`. Do not put two attributes together intending "use this source if the other is missing." `<package>` is a separate element, not a fourth attribute on `<mapper>`.

## 3. Registering via resource

### 3.1. Resource Is a Classpath Resource

```xml
<mappers>
    <mapper resource="mappers/CustomerMapper.xml"/>
</mappers>
```

With a standard Maven layout:

```text
src/main/java/
    example/mapper/CustomerMapper.java
    example/domain/Customer.java

src/main/resources/
    mybatis-config.xml
    mappers/CustomerMapper.xml
```

The name used in configuration is `mappers/CustomerMapper.xml`, not `src/main/resources/mappers/CustomerMapper.xml`.

When packaging, the build system must place that file onto the runtime classpath. Source directories are where developers organize the project; at runtime MyBatis looks up resources on the classpath, potentially inside a JAR.

Use `/` for resource paths. Avoid absolute paths tied to a developer's machine or relying on the current working directory.

### 3.2. XML Is Loaded; How Is the Interface Linked?

When parsing Mapper XML, MyBatis registers statements under the file's namespace. If the namespace matches the fully qualified name of a loadable Mapper interface and that interface is not yet registered, MyBatis's linking mechanism can register that interface.

With the example:

```text
namespace = example.mapper.CustomerMapper
statement id = findById
```

the fully qualified statement ID is:

```text
example.mapper.CustomerMapper.findById
```

Because the XML points its namespace at the right interface, registering via `resource` is usually sufficient for both loading SQL and calling `getMapper(CustomerMapper.class)`.

If the namespace were written as `customerSql`, the statement would belong to `customerSql.findById`. You could invoke it via string-based APIs if properly configured, but that is not the identifier interface `example.mapper.CustomerMapper` needs for its `findById` method.

### 3.3. When Should You Use resource?

This approach fits when:

- Mapper XML files are grouped in a folder like `mappers/`.
- You want to list loaded files explicitly.
- XML names or locations do not follow the interface's package path.
- You want resources bundled with the artifact and version-controlled alongside source code.

In MyBatis core, `resource` names a single concrete resource. Do not assume patterns like `classpath*:mappers/**/*.xml` are interpreted by `<mapper resource="...">` like Spring's resource resolver.

## 4. Registering via URL

```xml
<mappers>
    <mapper url="file:/opt/myapp/mappers/CustomerMapper.xml"/>
</mappers>
```

Unlike `resource`, `url` opens the XML source via a URL. The example uses `file:` to read a file external to the artifact.

### 4.1. A URL Is Not a Classpath Path

```text
resource="mappers/CustomerMapper.xml"
    → searches on the classpath

url="file:/opt/myapp/mappers/CustomerMapper.xml"
    → opens a URL to the specified file
```

A path like `H:\myapp\mappers\CustomerMapper.xml` is a Windows filesystem path, not a valid URL to paste verbatim into the `url` attribute.

When building a URL from a path in Java, use:

```java
String mapperUrl = mapperPath.toUri().toURL().toExternalForm();
```

Here `mapperPath` is a `java.nio.file.Path` pointing to the file. Converting through URI handles formatting and characters like spaces more reliably than manually prepending `file:`.

### 4.2. Namespace and Statement ID Rules Do Not Change

Whether XML comes from the classpath or a URL, namespace must still match the interface if calling through a Mapper proxy. Living outside a JAR does not alter the relationship between namespace, method name, and statement.

### 4.3. Operational Conditions to Verify

If loading Mapper XML from outside the artifact, verify:

- Does the process have permission to read that source?
- Is the content deployed in sync with Java interfaces and schemas?
- Is the XML source versioned and controlled?
- When the source cannot be read, how will the application surface the failure at startup?

URL is a resource-loading mechanism, not a hot-reload mechanism. Editing the file after the factory has been built does not automatically update active statements.

Never accept Mapper XML locations or content from untrusted request input. Mappers define executable SQL configuration and must be controlled as part of the application.

## 5. Registering via class

```xml
<mappers>
    <mapper class="example.mapper.CustomerMapper"/>
</mappers>
```

The `class` value is the fully qualified name of the Mapper interface. Do not point it to a result JavaBean, service class, or arbitrary DAO implementation class.

This approach starts from the interface. MyBatis reads SQL annotations on the interface and looks up a corresponding Mapper XML file by convention.

### 5.1. Annotation-Based Mapper

Example of another Mapper:

```java
package example.mapper;

import org.apache.ibatis.annotations.Select;

public interface HealthMapper {
    @Select("SELECT 1")
    Integer ping();
}
```

Registration:

```xml
<mappers>
    <mapper class="example.mapper.HealthMapper"/>
</mappers>
```

No XML is needed for `ping()` because SQL is declared via annotation. `SELECT 1` here is a probe query valid on the example's PostgreSQL database; verify syntax when using another DBMS.

### 5.2. XML Mapper Using the Same-Path Convention

For interface:

```text
example.mapper.CustomerMapper
```

MyBatis looks for the corresponding XML at resource path:

```text
example/mapper/CustomerMapper.xml
```

Matching source layout:

```text
src/main/java/example/mapper/CustomerMapper.java
src/main/resources/example/mapper/CustomerMapper.xml
```

"Same location" here means the same package path on the classpath after building. You are not required to place XML files inside the Java source folder. Many build systems do not automatically copy XML files from `src/main/java` into the artifact unless configured.

The XML still requires:

```xml
<mapper namespace="example.mapper.CustomerMapper">
```

and statement `id="findById"` if the interface has a `findById` method.

### 5.3. Why Can Registering via class Still Lack a Statement?

If the XML resides at:

```text
mappers/CustomerMapper.xml
```

the filename matches, yet the path differs from the convention `example/mapper/CustomerMapper.xml`.

When using only `<mapper class="example.mapper.CustomerMapper"/>`, MyBatis does not scan the entire classpath for any file with that name. The interface may register, yet `findById` lacks SQL because there is no annotation and the XML was not found.

Two clear solutions:

- Move the XML to the package-aligned path and keep `class` registration.
- Keep the XML in `mappers/` and register via `resource`, with namespace matching the interface.

Do not stack overlapping registration entries just to paper over a misunderstood XML lookup convention.

## 6. Registering via package

```xml
<mappers>
    <package name="example.mapper"/>
</mappers>
```

MyBatis scans the package to find and register Mapper interfaces per its mechanism, including subpackages supported by the scanner. Each registered interface goes through annotation reading and convention-based XML lookup.

### 6.1. Scans Interfaces, Not Arbitrary XML Files

Package registration does not mean:

```text
Find all *.xml files in the mappers/ folder
```

It starts from Java types. If Mapper XML files live in a separate folder outside the package path and are not loaded via another mechanism, package scanning alone will not locate SQL for those interfaces.

Matching layout example:

```text
src/main/java/example/mapper/CustomerMapper.java
src/main/java/example/mapper/OrderMapper.java

src/main/resources/example/mapper/CustomerMapper.xml
src/main/resources/example/mapper/OrderMapper.xml
```

Each XML file uses the namespace matching its own interface.

### 6.2. @Mapper Is Not Required in MyBatis Core

With MyBatis core's `<package name="example.mapper"/>`, do not assume only interfaces annotated with `@Mapper` are registered.

Keep the scanned package narrow enough to hold Mappers. Putting non-Mapper business interfaces inside the scanned scope can place them in the registry even though their methods have no corresponding SQL.

`@MapperScan` and Spring's auto-scan belong to a separate integration layer with their own rules and filtering options. Do not transfer one scanner's assumptions onto the other.

### 6.3. When Is package Suitable?

- The project has many Mappers following a consistent package structure.
- You want to reduce repetitive declaration lines.
- You control the contents of the scanned package and XML packaging.

With only a few Mappers or when explicitly restricting loaded resources, `resource` or `class` can be easier to audit.

## 7. Four Names That Must Match for Interface + XML Mappers

| Component | Example | Required Relationship |
|---|---|---|
| Interface fully qualified name | `example.mapper.CustomerMapper` | XML namespace must match when invoked via interface |
| XML namespace | `example.mapper.CustomerMapper` | Serves as the statement ID prefix |
| Method name | `findById` | Matches the `id` of the corresponding statement |
| Resource path | `mappers/CustomerMapper.xml` or `example/mapper/CustomerMapper.xml` | Matches the chosen loading strategy |

`resource` does not dictate namespace. Putting XML inside `mappers/` does not require the namespace to be `mappers.CustomerMapper`.

Nor does the XML filename automatically assign statement IDs. A `CustomerMapper.xml` file can still declare the wrong namespace or wrong `id` and must be inspected.

### Avoid Overloading Mapper Methods

Standard mapped statement identification is based on namespace and method name, not the full Java signature.

```java
Customer findById(long id);
Customer findById(String externalId);
```

These two methods tend to target the same statement ID and create an ambiguous parameter contract. Use names reflecting distinct operations, such as `findById` and `findByExternalId`.

Statement resolution for inherited methods has additional details, yet you should not rely on inheritance to compensate for a mismatched namespace or method name in standard setups.

## 8. Complete Example Using resource Registration

This example uses PostgreSQL and plain MyBatis. Assume MyBatis core and a compatible driver are on the runtime classpath, and the test database and account are prepared.

### 8.1. Schema and Sample Data

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);

INSERT INTO customers (id, email)
VALUES (42, 'demo@example.test');
```

These commands are for the chosen learning database. If the table or data already exists, organize test data appropriately rather than re-running blindly.

### 8.2. Result JavaBean

```java
package example.domain;

public class Customer {
    private Long id;
    private String email;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

The `example.mapper.CustomerMapper` interface uses the exact version from Section 1, without adding SQL annotations duplicating the XML.

### 8.3. File mappers/CustomerMapper.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mapper.CustomerMapper">
    <resultMap id="customerResultMap" type="example.domain.Customer">
        <id property="id" column="id"/>
        <result property="email" column="email"/>
    </resultMap>

    <select id="findById" resultMap="customerResultMap">
        SELECT id, email
        FROM customers
        WHERE id = #{id}
    </select>
</mapper>
```

`@Param("id")` on the method creates the parameter name referenced by XML. This is the parameter contract, distinct from the namespace used for statement lookup.

### 8.4. File mybatis-config.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <environments default="local">
        <environment id="local">
            <transactionManager type="JDBC"/>
            <dataSource type="POOLED">
                <property name="driver" value="org.postgresql.Driver"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.username}"/>
                <property name="password" value="${db.password}"/>
            </dataSource>
        </environment>
    </environments>
    <mappers>
        <mapper resource="mappers/CustomerMapper.xml"/>
    </mappers>
</configuration>
```

### 8.5. Bootstrap and Mapper Invocation

```java
package example;

import java.io.Reader;
import java.util.Properties;

import example.domain.Customer;
import example.mapper.CustomerMapper;

import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public class MapperRegistrationDemo {
    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.setProperty("db.url", requiredEnv("DB_URL"));
        properties.setProperty("db.username", requiredEnv("DB_USERNAME"));
        properties.setProperty("db.password", requiredEnv("DB_PASSWORD"));

        SqlSessionFactory factory;
        try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder()
                .build(reader, "local", properties);
        }

        PooledDataSource pool = (PooledDataSource) factory.getConfiguration()
            .getEnvironment()
            .getDataSource();

        try {
            Configuration configuration = factory.getConfiguration();
            if (!configuration.hasMapper(CustomerMapper.class)) {
                throw new IllegalStateException("Mapper not registered");
            }
            if (!configuration.hasStatement(
                    "example.mapper.CustomerMapper.findById")) {
                throw new IllegalStateException("Statement not loaded");
            }

            try (SqlSession session = factory.openSession()) {
                CustomerMapper mapper = session.getMapper(CustomerMapper.class);
                Customer customer = mapper.findById(42L);
                if (customer == null) {
                    throw new IllegalStateException("Test data missing");
                }
                System.out.println("Customer ID: " + customer.getId());
            }
        } finally {
            pool.forceCloseAll();
        }
    }
}
```

The program passes `DB_URL`, `DB_USERNAME`, and `DB_PASSWORD` environment variables explicitly into configuration properties. It verifies both the interface and statement before querying, and closes the session and program-owned pool.

`hasMapper` and `hasStatement` verify configuration state, yet do not prove SQL is valid against the schema or data mapping is correct. Running the query against test data provides the next layer of integration evidence.

## 9. Switching the Example to class or package

### Switching to class

Make both changes together:

1. Move the XML from `mappers/CustomerMapper.xml` to resource `example/mapper/CustomerMapper.xml`.
2. Replace the registration section with:

```xml
<mappers>
    <mapper class="example.mapper.CustomerMapper"/>
</mappers>
```

Keep the namespace and statement IDs unchanged.

### Switching to package

Keep the package-aligned XML layout, then use:

```xml
<mappers>
    <package name="example.mapper"/>
</mappers>
```

Do not keep an extra `resource` line for the same Mapper just because the previous example used it. The snippets in this section are alternative configurations, not additive entries.

### Switching to URL

Keep the XML content but place the file at a controlled external deployment path, then replace the resource entry with the exact URL:

```xml
<mappers>
    <mapper url="file:/opt/myapp/mappers/CustomerMapper.xml"/>
</mappers>
```

You do not need to change the namespace to the file path. Only the XML lookup mechanism changes.

## 10. Java API Corresponding to Interface Registration

When configuring MyBatis in Java, you can register interfaces or packages before building the factory:

```java
configuration.addMapper(CustomerMapper.class);
```

or:

```java
configuration.addMappers("example.mapper");
```

These calls still follow annotation reading and interface-path XML lookup rules. `addMapper(CustomerMapper.class)` does not automatically locate XML placed in an arbitrary directory.

To load an XML file at a custom path in Java configuration, use an explicit XML loading mechanism; do not assume `addMapper` replaces all resource loading.

Complete registration before sharing the factory for work. Modifying Mapper configuration dynamically while threads are executing is not a normal MyBatis usage pattern.

## 11. Avoiding Duplicate Registration and Duplicate Statement Definitions

### 11.1. Interface Added Multiple Times

```xml
<mappers>
    <mapper resource="mappers/CustomerMapper.xml"/>
    <mapper class="example.mapper.CustomerMapper"/>
</mappers>
```

If the XML already linked and registered the interface, adding the interface again can trigger a duplicate Mapper error. Some loading paths track loaded resources to skip re-parsing, yet you should not rely on that to design overlapping registration sources.

Declaration order and resource identification can produce varying symptoms. The clear approach is choosing one primary registration path per Mapper.

### 11.2. One Method Having SQL in Both Annotation and XML

```java
@Select("SELECT id, email FROM customers WHERE id = #{id}")
Customer findById(@Param("id") long id);
```

If XML also declares `select id="findById"` under the same namespace, both sources try to register statement:

```text
example.mapper.CustomerMapper.findById
```

Do not treat this as a precedence mechanism where annotations or XML always win. This is a definition conflict that must be resolved.

One interface can use annotations for one method and XML for another, provided statements are not defined twice and configuration stays clear.

### 11.3. Two XML Files Sharing a Namespace

Two files sharing a namespace but containing different statements are not inherently invalid. However, you must carefully manage how each file is loaded, internal IDs, and cross-references.

If both declare the exact same fully qualified statement, a duplicate configuration error normally occurs. For learners, keeping one primary XML file per Mapper simplifies tracking.

## 12. Common Errors and How to Distinguish Them

| Symptom | Potentially Wrong State | What to Check |
|---|---|---|
| Reports interface is not known to MapperRegistry | Interface not registered | `hasMapper`, `mappers` section, package scope |
| `Invalid bound statement (not found)` when calling method | Interface exists but matching statement is missing | Namespace, method name, whether XML was loaded |
| Cannot read Mapper resource | Resource missing from classpath or wrong name | Resource path and packaged artifact |
| Cannot read URL | Bad URL, missing file, or permissions | URI/URL, deployment location, process permissions |
| Error that mapped statement already exists | SQL defined multiple times | Duplicate XML, duplicate annotation, multiple loading paths |
| Type alias error or result class not found | XML was read but type is wrong | Fully qualified class name, alias, runtime classpath |
| Mapper callable but parameter not found | Parameter contract mismatch | `@Param`, property names, placeholders |
| Mapper runs but data maps incorrectly | Result config or column names mismatch | `resultMap`, column aliases, Java types, `TypeHandler` |
| Runs in IDE but fails after packaging | Resource not included in artifact | Resource copying config and runtime path |

`Invalid bound statement` does not mean database connectivity failed. MyBatis may not even reach acquiring a connection or executing SQL when it discovers a missing statement.

Conversely, successful Mapper registration does not validate SQL syntax, table names, or permissions against the DBMS. Those require a real integration call.

### Concise Triage Checklist

```text
1. Is the interface in Configuration?
2. Is the full statement ID in Configuration?
3. Which XML or annotation provides that statement?
4. Does the loading path locate the source in the deployed artifact?
5. If configuration is right, does the fault lie in parameters, SQL, mapping, or connectivity?
```

## 13. When Integrating with Spring Boot

In plain MyBatis, `Configuration.addMapper`, `<mapper>`, and `<package>` register Mappers in MyBatis configuration. They do not automatically create beans in the Spring ApplicationContext.

MyBatis–Spring provides mechanisms to create Mapper beans, scan interfaces, and bind them to Spring-managed sessions/factories. MyBatis Spring Boot Starter adds auto-configuration within the scope supported by the starter version.

Distinguish:

| Mechanism | Primary Scope |
|---|---|
| `<package name="..."/>` in MyBatis XML | Registers interfaces inside MyBatis core |
| `@MapperScan` | Spring integration's Mapper scanning and bean creation mechanism |
| Integration mapper-locations setting | Finds and loads Mapper XML files via integration mechanism |

Pattern-based XML discovery in Spring does not prove that same pattern works inside MyBatis core's `resource`. Similarly, Spring injecting a Mapper bean does not remove the requirement for each method to have a valid statement.

When there are multiple `SqlSessionFactory` instances, each Mapper must bind to the appropriate factory. An interface having its statement inside Factory A is not enough if the Mapper executes via Factory B.

## 14. Choosing a Registration Method by Project Structure

| Structure or Need | Approach to Consider |
|---|---|
| XML grouped in a `mappers/` folder | `resource` for specific files |
| Mappers mainly use annotations | `class` or `package` |
| Many interfaces and XML files share package paths | `package` with clear scan scope |
| Want an explicit list of interfaces | `class` per Mapper |
| XML deployed outside artifact under a separate contract | `url`, paired with permissions and version control |
| Spring Boot application | Integration registration and XML loading mechanisms, avoiding overlapping configs |

Decisions should be codified into project conventions: where XML lives, how namespaces are written, whether interfaces are scanned or listed, and each Mapper's single source of statement definitions. Clear conventions catch errors early from resource layout alone.

## 15. Self-Check

### Scenario 1: Right Filename, Wrong Path

The interface is `example.mapper.CustomerMapper`, XML sits at `mappers/CustomerMapper.xml`, and config uses only `class`. Why can `getMapper` succeed while `findById` fails?

**Hint:** The interface is registered, yet the XML is not at the default path `example/mapper/CustomerMapper.xml`. Move the file to follow the convention or switch to `resource` loading.

### Scenario 2: Resource Loaded but Namespace Differs from Interface

XML has namespace `customerSql`, `resource` config is right, and the interface is `example.mapper.CustomerMapper`. Should you just rename the XML file to fix it?

**Hint:** No. The namespace–interface relationship is broken; filename does not determine the statement ID needed by the proxy.

### Scenario 3: Package Scan Without @Mapper

In MyBatis core, does `<package name="example.mapper"/>` require every interface to be annotated with `@Mapper`?

**Hint:** No. Do not apply another integration layer's scan filter to the core mechanism. Keep the scanned package narrowly scoped to actual Mappers.

### Scenario 4: SQL Duplicated in Annotation and XML

The same method `findById` has `@Select` and a `<select id="findById">`. Can this act as a fallback?

**Hint:** No. That can cause a duplicate statement definition conflict, not a fallback between two sources.

### Scenario 5: Mapper Fully Registered

`hasMapper` and `hasStatement` both return true. Does that prove `Customer` results will always be correct?

**Hint:** Not yet. Test the SQL against the target database and verify parameters, mappings, and returned data.

When configuring Mappers, check both the source lookup path and the identifiers inside that source. `resource` and `url` start from XML; `class` and `package` start from interfaces. Connecting both sides properly ensures every Java call finds its SQL statement and proceeds smoothly through parameter binding, execution, and result mapping.