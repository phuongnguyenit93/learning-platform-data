# Declaring Properties and Configuration Value Precedence

## Lesson Objectives

The same MyBatis configuration key can appear inside the `<properties>` element, in an external file, and in a `Properties` object passed from Java code. Without understanding the precedence order, an application can connect with valid syntax to the wrong host, use the wrong account, or apply an unexpected value.

This lesson belongs to the **Configuration** chapter of the **MYBATIS** module and focuses on the properties mechanism in MyBatis core. It forms the basis for configuring Mappers, `SqlSession`, result mapping, `TypeHandler`, transactions, cache, batching, and data sources, while also helping distinguish MyBatis configuration from Spring Boot-managed configuration during later integration.

After this lesson, you will be able to:

- Declare properties directly, from a classpath resource, or from a URL.
- Determine the effective value when a single key has multiple sources.
- Pass properties from Java and connect them explicitly with deployment environment configuration.
- Use placeholders, default values, and custom default-value separators within the right scope.
- Distinguish `${...}` in configuration from `#{...}` and `${...}` in SQL Mappers.
- Diagnose missing keys, wrong paths, and unintended overrides.

## 1. Properties Are Variables Used When Reading Configuration

Example:

```xml
<dataSource type="POOLED">
    <property name="driver" value="${db.driver}"/>
    <property name="url" value="${db.url}"/>
    <property name="username" value="${db.username}"/>
    <property name="password" value="${db.password}"/>
</dataSource>
```

The strings `${db.driver}`, `${db.url}`, `${db.username}`, and `${db.password}` are replaced with values from the configuration variable set that MyBatis is using while reading the document.

For instance, if `db.url` equals:

```text
jdbc:postgresql://localhost:5432/mybatis_lab
```

then the `url` property of the data source receives that string. The dot in the key name is simply part of the name; it does not mean MyBatis automatically accesses a Java object named `db`.

Properties are not JDBC parameters. Substituting `${db.url}` does not create a `?` placeholder in an SQL query and does not participate in `PreparedStatement` binding.

### The Properties Set and Where It Is Used

```mermaid
flowchart TD
    A[Child property in XML] --> M[Merge properties]
    B[Resource file or URL] --> M
    C[Properties passed from Java] --> M
    M --> V[Effective configuration variable set]
    V --> E[Environment and DataSource]
    V --> S[Settings and placeholder-supporting attributes]
    V --> R[Mapper configuration when parsed]
```

Merging takes place while building the configuration. The effective variable set and values transferred into configuration objects are not a per-request auto-refreshing mechanism.

## 2. Three Properties Sources and Precedence Order

In MyBatis core's `<properties>` mechanism, the merge order from lowest to highest precedence is:

1. `<property>` elements written directly inside `<properties>`.
2. Values read from the file specified by `resource` or `url`.
3. Values in the `Properties` object passed into `SqlSessionFactoryBuilder`'s `build` method.

| Source | Precedence Level | When Key Names Collide |
|---|---|---|
| Child property in XML | Lowest | Can be overridden by an external file or Java code |
| External file via `resource` or `url` | Intermediate | Overrides child properties; can be overridden by Java code |
| `Properties` passed at build time | Highest among these three sources | Overrides the other two sources |

This is the specific order of MyBatis core, not the precedence table for all OS environment variables, system properties, or Spring Boot.

### Not a Full-Set Replacement

Suppose the higher-precedence source contains only the key `db.username`. That key is overridden; other keys such as `db.driver` or `db.url` can still retain values from lower-precedence sources.

```text
Lower source:  db.driver, db.url, db.username
Higher source: db.username
Result:        all three keys remain present, only db.username changes value
```

Therefore, do not assume that passing a `Properties` object to the builder automatically discards all defaults or external file values.

## 3. Direct Declaration in XML

```xml
<properties>
    <property name="db.driver" value="org.postgresql.Driver"/>
    <property name="db.url"
              value="jdbc:postgresql://localhost:5432/mybatis_lab"/>
    <property name="db.username" value="local_user"/>
</properties>
```

This approach suits non-sensitive default values or a practice example. Do not package real passwords inside the application's XML file.

In the MyBatis configuration document, `<properties>` comes before subsequent configuration sections such as `<settings>`, `<typeAliases>`, `<environments>`, and `<mappers>` in the required structural order.

Do not scatter multiple `<properties>` blocks arbitrarily as a "gradual override" mechanism in the same file. Use the proper MyBatis structure and supported merge sources.

### One Key Should Have One Clear Role

Names like `db.url`, `db.username`, and `app.environment` indicate scope better than generic names like `url`, `name`, or `id`.

Scoped names also reduce the risk of colliding with variables in SQL Mappers, because configuration properties can be applied when parsing Mapper documents. However, naming conventions do not replace access control or value validation.

## 4. Reading Properties from a Classpath Resource

```xml
<properties resource="config/database.properties">
    <property name="db.driver" value="org.postgresql.Driver"/>
    <property name="db.username" value="xml_user"/>
</properties>
```

Suppose resource `config/database.properties` contains:

```properties
db.url=jdbc:postgresql://localhost:5432/mybatis_lab
db.username=file_user
```

After reading the XML and external file:

| Key | Effective Value | Explanation |
|---|---|---|
| `db.driver` | `org.postgresql.Driver` | Only present in child property |
| `db.url` | URL in file | Added from external file |
| `db.username` | `file_user` | External file overrides `xml_user` |

The `resource` name is resolved on the classpath via MyBatis's resource loader. In a typical Maven project, the source location might be:

```text
src/main/resources/config/database.properties
```

While the name used in XML remains:

```text
config/database.properties
```

Do not hardcode `src/main/resources` into the resource name when running a packaged artifact. Source directories and the runtime classpath are two different concepts.

If a declared resource does not exist or cannot be read, do not expect MyBatis to silently ignore it and fall back to child properties. Failures loading configuration sources must be detected and handled.

## 5. Reading from a URL

You can use the `url` attribute instead of `resource`:

```xml
<properties url="file:/opt/myapp/config/database.properties">
    <property name="db.driver" value="org.postgresql.Driver"/>
</properties>
```

`url` must be a valid URL; not every OS file path string automatically forms a valid URL. For paths containing spaces or special characters, construct the URL/URI via Java APIs and pass it into configuration rather than manually concatenating strings.

### Resource and URL Are Mutually Exclusive Alternatives

Do not declare both like this:

```xml
<!-- Invalid configuration -->
<properties resource="config/database.properties"
            url="file:/opt/myapp/config/database.properties"/>
```

MyBatis does not interpret this as a list of two files to load sequentially. For a single `<properties>` block, choose either `resource` or `url`.

If the application needs to merge multiple files according to a custom policy, make that order explicit in Java code, build a resulting `Properties` object, and pass it to the builder. There are then two levels to distinguish: the merge order implemented by application code, and the order in which MyBatis applies that resulting set against XML sources.

## 6. Passing Properties from Java

Common builder overloads allow passing a properties set when constructing the factory:

```java
build(reader, properties);
build(reader, environmentId, properties);
```

Example:

```java
Properties runtimeProperties = new Properties();
runtimeProperties.setProperty("db.username", "runtime_user");
runtimeProperties.setProperty("db.password", requiredEnv("DB_PASSWORD"));

try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder()
        .build(reader, "local", runtimeProperties);
}
```

`requiredEnv` is an application-provided helper method, defined in the complete example in Section 7. MyBatis does not automatically invoke this helper or convert all OS environment variables into properties.

### Result When All Three Sources Share a Key

Continuing the example:

```text
XML:             db.username = xml_user
External file:   db.username = file_user
Java Properties: db.username = runtime_user
```

The final value is `runtime_user`.

If Java passes only `db.password`, `db.username` remains `file_user`. Higher precedence only applies to keys actually present in the passed set.

### An Empty String Is Still a Value

```java
runtimeProperties.setProperty("db.username", "");
```

This key is still present and can override `file_user` with an empty string. It does not mean "ignore this key and take the default."

If you want to preserve the value from a lower-precedence source, omit that key from the overrides set. If a required key must not be empty, validate it before building rather than waiting for an authentication failure at connection time.

`Properties.setProperty` takes strings; do not pass `null` to represent a missing value. Decide whether to omit the key or fail early according to your application's configuration contract.

## 7. End-to-End Example with All Three Sources

The example uses PostgreSQL and plain MyBatis. Assume MyBatis core and a compatible driver are on the classpath. The goal is to observe configuration merging and run a check query, not to build a domain schema.

### 7.1. File config/database.properties

```properties
db.url=jdbc:postgresql://localhost:5432/mybatis_lab
db.username=file_user
```

### 7.2. File mybatis-config.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <properties resource="config/database.properties">
        <property name="db.driver" value="org.postgresql.Driver"/>
        <property name="db.username" value="xml_user"/>
    </properties>

    <environments default="local">
        <environment id="local">
            <transactionManager type="JDBC"/>
            <dataSource type="POOLED">
                <property name="driver" value="${db.driver}"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.username}"/>
                <property name="password" value="${db.password}"/>
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper class="example.ProbeMapper"/>
    </mappers>
</configuration>
```

### 7.3. Probe Mapper

```java
package example;

import org.apache.ibatis.annotations.Select;

public interface ProbeMapper {
    @Select("SELECT 1")
    Integer ping();
}
```

### 7.4. Bootstrap Program

```java
package example;

import java.io.Reader;
import java.util.Objects;
import java.util.Properties;

import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public class PropertiesDemo {
    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        Properties overrides = new Properties();
        overrides.setProperty("db.username", requiredEnv("DB_USERNAME"));
        overrides.setProperty("db.password", requiredEnv("DB_PASSWORD"));

        String externalUrl = System.getenv("DB_URL");
        if (externalUrl != null && !externalUrl.trim().isEmpty()) {
            overrides.setProperty("db.url", externalUrl);
        }

        SqlSessionFactory factory;
        try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder()
                .build(reader, "local", overrides);
        }

        PooledDataSource pool = (PooledDataSource) factory.getConfiguration()
            .getEnvironment()
            .getDataSource();

        try {
            Properties effective = factory.getConfiguration().getVariables();
            System.out.println("Configured driver: "
                + effective.getProperty("db.driver"));
            System.out.println("Username came from runtime overrides: "
                + Objects.equals(
                    effective.getProperty("db.username"),
                    overrides.getProperty("db.username")
                ));

            try (SqlSession session = factory.openSession()) {
                Integer result = session.getMapper(ProbeMapper.class).ping();
                if (!Objects.equals(result, 1)) {
                    throw new IllegalStateException("Probe query failed");
                }
                System.out.println("Connection check: PASS");
            }
        } finally {
            pool.forceCloseAll();
        }
    }
}
```

Casting to `PooledDataSource` is valid because the XML selected MyBatis's `POOLED`. With HikariCP or an infrastructure-provided data source, shutdown differs and must respect resource ownership.

The program does not print passwords or the entire configuration variable set. `getVariables()` is useful for inspecting the merge, but the variable set may contain secrets.

### 7.5. Predicted Outcome Table

Suppose `DB_USERNAME=runtime_user`, `DB_PASSWORD` is provided, and `DB_URL` is absent:

| Key | Winning Source | Final Value |
|---|---|---|
| `db.driver` | Child property | `org.postgresql.Driver` |
| `db.url` | External file | PostgreSQL URL from file |
| `db.username` | Java Properties | `runtime_user` |
| `db.password` | Java Properties | Value from environment variable, not logged |

If `DB_URL` is also supplied, the program puts it into `overrides`, so that URL beats the external file's URL. Java code produces this behavior; the variable name `DB_URL` itself is not an automatic mapping rule in MyBatis core.

The `SELECT 1` query confirms the basic connectivity path to PostgreSQL. It does not prove business SQL, complex mappings, or write transactions work properly.

## 8. Default Values in Placeholders

MyBatis supports default property value syntax when the corresponding feature is enabled:

```xml
<properties>
    <property name="org.apache.ibatis.parsing.PropertyParser.enable-default-value"
              value="true"/>
</properties>
```

You can then write:

```xml
<property name="username" value="${db.username:local_user}"/>
```

If the key `db.username` is not found, the default value is `local_user`. Do not assume this default-value feature is always enabled.

### 8.1. Defaults Do Not Replace an Empty Value

If the key `db.username` is present with value `""`, that value is still used. The default syntax is not a "pick the first non-empty string" function.

| Key State | Result When Defaults Enabled |
|---|---|
| `db.username` absent | Uses `local_user` |
| Present with value `runtime_user` | Uses `runtime_user` |
| Present with empty string | Uses empty string |

For mandatory keys such as production endpoints or passwords, reporting a missing configuration is usually clearer than using a default that could cause the application to connect elsewhere unexpectedly.

### 8.2. Changing the Default Separator

The `:` character can conflict with property names containing colons or expressions placed inside `${...}`, such as ternary expressions in dynamic SQL.

You can choose a different separator:

```xml
<properties>
    <property name="org.apache.ibatis.parsing.PropertyParser.enable-default-value"
              value="true"/>
    <property name="org.apache.ibatis.parsing.PropertyParser.default-value-separator"
              value="?:"/>
</properties>
```

The corresponding default-value syntax then becomes:

```xml
<property name="username" value="${db.username?:local_user}"/>
```

Do not change the separator in configuration while leaving placeholders using the old syntax. Check all relevant usages.

The keys controlling `PropertyParser` are themselves properties. Higher-precedence sources can alter them, so when placeholder behavior differs from expectations, inspect the effective variable set as well.

## 9. What PropertyParser Does Not Do for the Application

### 9.1. Does Not Automatically Import All OS Environment Variables

In plain MyBatis:

```text
DB_USERNAME exists in the OS environment
```

does not automatically mean:

```text
db.username exists in the MyBatis variable set
```

The application needs to read `System.getenv(...)`, construct appropriate keys, and pass `Properties`, as shown in Section 7.

Similarly, Java system properties read via `System.getProperty(...)` do not automatically take higher precedence than the XML file unless the application puts them into the set passed to MyBatis.

If you intentionally pass `System.getProperties()` to the builder, the keys present in that set are applied as the Java Properties source. Consider key scoping rather than injecting too much unrelated configuration.

### 9.2. Not a General-Purpose Recursive Configuration Resolver

Do not design configuration assuming MyBatis will resolve multi-level placeholders in any desired order:

```properties
base.host=localhost
db.url=jdbc:postgresql://${base.host}:5432/mybatis_lab
```

Placeholder substitution does not imply an unbounded recursive interpolation engine for all values inside a properties file. If you need to combine multiple fields to build a URL, construct the complete value in an explicit configuration step and pass it in.

Also avoid declaring multiple child properties that depend on each other's order of appearance and expecting them to behave like variable assignments in a program.

### 9.3. Does Not Automatically Convert to Every Configuration Type

Properties represent string values. When a value is used for a numeric setting, boolean setting, or data source property, the configuration reader interprets it according to the corresponding rules.

A string that is present but malformed can still fail when building configuration. Checking "the key exists" is not enough to confirm the value is valid.

## 10. Distinguishing Configuration Placeholders from SQL Parameters

| Syntax and Location | Primary Timing / Meaning | Creates JDBC Bind? |
|---|---|---|
| `${db.url}` in data source configuration | Property substitution when reading configuration | No |
| `#{customerId}` in SQL Mapper | Creates value mapping for JDBC statement | Yes, in standard PreparedStatement usage |
| Remaining `${sortColumn}` in dynamic SQL | Text insertion from dynamic SQL context | No |

Example of proper value binding:

```xml
<select id="findById" resultType="example.Customer">
    SELECT id, email
    FROM customers
    WHERE id = #{customerId}
</select>
```

`customerId` is a parameter of the Mapper call and should not be put into global properties just to vary per user.

### 10.1. Avoid Name Collisions with Dynamic SQL Variables

A `${...}` in a Mapper can be processed during document parsing if it matches a configuration property. Remaining expressions may be handled later by the dynamic SQL engine.

If you define a global property named `sortColumn` while also using `${sortColumn}` intending to take it from each call's parameter, you may observe unexpected behavior because the name was already resolved during configuration parsing.

Give configuration properties clearly scoped names and avoid reusing those names for request data. For sort column selection, prefer `choose` or mapping to a predefined allowlist rather than interpolating untrusted input directly.

### 10.2. Properties Do Not Make SQL Text Interpolation Safe

If a configuration property is used as a schema name or SQL fragment, that value still becomes raw SQL text. Only accept controlled, syntactically valid values; do not convert request input into global properties and use `${...}`.

In data positions, use `#{...}`. For identifiers such as column names, table names, or schemas, design an allowlist and validate values, because JDBC binding cannot replace SQL identifiers.

## 11. When Configuration Changes Take Effect

A change to a properties file on disk does not automatically update an already created data source. Likewise, mutating the original `Properties` object after the factory has been built is not a guaranteed reload mechanism.

Steps to distinguish:

```text
Merge properties
    → substitute placeholders while reading configuration
    → create DataSource, settings, Mappers, and related objects
    → use the constructed configuration
```

Even if you replace the variables map inside `Configuration`, values already transferred to the DataSource or strings already processed do not revert to placeholder state to be re-evaluated.

Do not mutate shared properties per request to route tenants or switch accounts. In multithreaded applications, this also risks concurrent tasks observing different configurations. Design a proper data source routing strategy or separate configuration lifecycle matching the requirements.

If configuration reload is required, design controlled creation of new resources, traffic cutover, and closure of old resources. That goes beyond editing a single properties key.

## 12. Encoding and Loading Properties Files

Distinguish XML encoding from `.properties` file encoding.

- XML has its own encoding declaration, e.g., `encoding="UTF-8"`.
- How `.properties` is read depends on the loading API. MyBatis's resource properties loader uses Java's Properties mechanism; do not assume it always reads UTF-8 simply because the XML file is UTF-8.
- With `Properties.load(InputStream)`, the traditional rule is ISO-8859-1 with Unicode escapes for characters outside that range.

Example of escaping in a properties file:

```properties
app.label=C\u1ea5u h\u00ecnh MyBatis
```

If you want to specify UTF-8 explicitly for a file loaded by application code, load it with a charset-aware `Reader` and pass the result to the builder:

```java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties properties = new Properties();
try (Reader reader = Files.newBufferedReader(
        Path.of("config", "database.properties"),
        StandardCharsets.UTF_8)) {
    properties.load(reader);
}
```

This snippet uses `Path.of`, requiring a Java version that supports that API. It reads a filesystem path under application control, unlike `resource` on the classpath.

If an external file is also declared inside `<properties>`, the set loaded by Java and passed to the builder takes higher precedence for colliding keys. Choose the loading path deliberately and avoid reading the same file through two paths just to create a confusing override layer.

Besides encoding, note the `.properties` format's escaping rules for backslashes and special characters. A Windows path should not be pasted literally into a properties file without considering format escaping rules.

## 13. When Integrating with Spring Boot

Spring Boot has its own configuration system that aggregates configuration files, environment variables, startup arguments, and other sources according to Spring's rules.

The precedence order in Section 2 describes MyBatis core only. It does not mean child properties in MyBatis XML always rank below every OS environment variable in any Boot application.

Trace the actual data flow:

```text
Spring configuration sources
    → binding / integration configuration mechanism
    → DataSource or configuration properties passed to MyBatis
    → MyBatis applies the inputs it receives
```

In typical Boot integration, `spring.datasource.*` configures the data source via Boot's mechanism. MyBatis properties serve MyBatis configuration and placeholders supplied by the integration. These two configuration spaces do not automatically unify just because both contain `username` or `url`.

Do not add an independent environment/DataSource in MyBatis XML to try overriding a Spring-managed DataSource without understanding lifecycle and transaction coordination. Choose clear data source ownership.

When a value is wrong in a Boot application, check both Spring-side binding and the value actually received by the MyBatis or DataSource object rather than applying a single global precedence table to the entire system.

## 14. Diagnosing Common Scenarios

| Symptom | Cause to Check | Verification Method |
|---|---|---|
| Account differs from XML value | External file or Java Properties overrode it | Tabulate sources for that specific key |
| URL still contains `${db.url}` or app reports invalid URL | Missing key or source not loaded | Check key name and effective variable set |
| OS environment variable exists but MyBatis lacks key | Missing mapping step into Properties | Check `System.getenv` code and passed keys |
| Default value not used | Feature not enabled or key holds empty string | Check parser control keys and key presence |
| Error when declaring both resource and URL | Two mutually exclusive sources used together | Pick one attribute or merge in Java |
| Runs in IDE but fails when packaged | Confusing classpath resource with source path | Check packaged artifact contains resource at right location |
| Text values have garbled encoding | Properties loading API mismatches file encoding | Specify API and charset or use escapes |
| Edited file but app does not switch connection | Resources already built from old config | Check actual initialization/reload mechanism |
| SQL uses unexpected fixed value | Global property collides with Mapper placeholder name | Check property names and placeholder resolution timing |

If a placeholder remains unresolved, do not assume every case fails immediately at the same spot. An unsuitable value may only fail during type conversion, data source creation, or connection acquisition. Validating mandatory inputs before building makes errors clearer.

During diagnostics, you may log which keys are present and which source supplied them. For secrets, log only "provided/missing" status or source labels—never print values.

## 15. Self-Check

### Scenario 1: Key Collision Across Three Sources

```text
Child property:  app.mode = local
External file:   app.mode = test
Java Properties: app.mode = staging
```

What is the final value?

**Hint:** `staging`, because the set passed from Java has the highest precedence among the three MyBatis sources considered.

### Scenario 2: Overriding Only One Key

Java passes only `db.password`. The external file has `db.url` and `db.username`. Are the two keys in the file lost?

**Hint:** No. Merging happens per key; keys not overridden by a higher source are preserved.

### Scenario 3: Empty String and Default Value

Default values are enabled, the placeholder is `${db.username:local_user}`, and Java passes `db.username=""`. Is the result `local_user`?

**Hint:** No. The key is present with an empty string; default values resolve missing keys, not empty strings.

### Scenario 4: OS Environment Variable

`DB_URL` exists, while XML uses `${db.url}`. Does plain MyBatis automatically find the right value?

**Hint:** Do not assume so. The application must map environment variables into properties or use an integration layer that explicitly performs that mapping.

### Scenario 5: Per-Request Data

Should you put `customerId` into global properties and update it before each Mapper call?

**Hint:** No. Per-call data belongs to Mapper parameters and is typically bound with `#{customerId}`. Global properties belong to configuration, not the request data channel.

When reading MyBatis configuration, trace each key with three questions: which source did it come from, which source has authority to override it, and at what point is the value used. Tracing this way explains the effective configuration without randomly editing XML, environment variables, or dependencies.